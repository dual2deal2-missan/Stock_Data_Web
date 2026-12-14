# -*- coding: utf-8 -*-
"""Personal Japanese stock history downloader, browser edition."""
import re
import hashlib
import hmac
import time
import unicodedata
from datetime import datetime, timedelta, timezone

LIMIT = 16
COLUMNS = ['Code', 'Name', 'Date', 'Open', 'High', 'Low', 'Close', 'Volume', 'AdjClose']


def normalize_code(value):
    value = unicodedata.normalize('NFKC', value).strip().upper()
    if value.endswith('.T'):
        value = value[:-2]
    if value and not re.fullmatch(r'[0-9][0-9A-Z]{3}', value):
        raise ValueError(f'銘柄コードが正しくありません: {value}')
    return value


def normalize_slots(values):
    return list(dict.fromkeys(code for value in values if (code := normalize_code(value))))


def saved_codes(value):
    try:
        return normalize_slots(value.split(','))[:LIMIT]
    except ValueError:
        return []


def fetch_stock(yf, code):
    ticker = yf.Ticker(code + '.T')
    data = ticker.history(period='1y', interval='1d', auto_adjust=False,
                          actions=False, timeout=15, raise_errors=True)
    if data.empty:
        raise ValueError('株価データがありません')
    cols = ['Open', 'High', 'Low', 'Close', 'Volume', 'Adj Close']
    if not set(cols).issubset(data.columns):
        raise ValueError('必要な株価項目が不足しています')
    data = data[cols].dropna(subset=['Open', 'High', 'Low', 'Close'])
    if data.empty:
        raise ValueError('有効な日足データがありません')
    name = ''
    try:
        meta = ticker.history_metadata or {}
        name = meta.get('longName') or meta.get('shortName') or ''
    except Exception:
        pass
    if not name:
        try:
            info = ticker.info or {}
            name = info.get('longName') or info.get('shortName') or ''
        except Exception:
            pass
    out = data.rename(columns={'Adj Close': 'AdjClose'}).copy()
    out['Date'] = out.index.strftime('%Y-%m-%d')
    out['Code'] = code
    out['Name'] = name
    return out[COLUMNS].drop_duplicates(subset=['Code', 'Date']), name


def download_all(yf, pd, codes, notify=None):
    frames, failures, warnings, logs = [], [], [], []
    for i, code in enumerate(codes, 1):
        if notify:
            notify(i-1, f'{code} を取得中... ({i}/{len(codes)})')
        try:
            frame, name = fetch_stock(yf, code)
            frames.append(frame)
            if not name:
                warnings.append(f'{code}: 銘柄名を取得できませんでした（空欄）')
            if frame[['Volume', 'AdjClose']].isna().any().any():
                warnings.append(f'{code}: 出来高または調整後終値に欠損があります')
            logs.append(f'{code}  {name}  {len(frame)} 行  OK')
        except Exception as exc:
            failures.append((code, str(exc)))
            logs.append(f'{code}  失敗: {exc}')
        if notify:
            notify(i, f'{i}/{len(codes)} 銘柄の処理完了')
    output = None
    if frames:
        output = pd.concat(frames, ignore_index=True).sort_values(['Code', 'Date']).reset_index(drop=True)
    return output, failures, warnings, logs


def csv_payload(output, failures, now=None):
    now = now or datetime.now(timezone(timedelta(hours=9)))
    day = now.strftime('%Y%m%d')
    suffix = '_partial' if failures else ''
    return f'Stock_Data_{day}{suffix}.csv', output.to_csv(index=False, na_rep='').encode('utf-8-sig')


def password_token(password):
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


def login_attempt(st, expected):
    state = st.session_state
    supplied = state.pop('_login_password', '')
    if time.monotonic() < state.get('_login_locked_until', 0):
        return
    if hmac.compare_digest(password_token(supplied), password_token(expected)):
        state['_auth_token'] = password_token(expected)
        for key in ('_login_failures', '_login_locked_until', '_login_error'):
            state.pop(key, None)
    else:
        failures = state.get('_login_failures', 0) + 1
        state['_login_error'] = True
        if failures >= 5:
            state['_login_locked_until'] = time.monotonic() + 30
            failures = 0
        state['_login_failures'] = failures


def logout(st):
    # Remove login state, downloaded data and widget values for this session.
    # Bookmarked codes in the URL intentionally remain as in version 1.
    st.session_state.clear()


def require_login(st):
    try:
        expected = st.secrets['app_password']
    except Exception:
        expected = None
    if not isinstance(expected, str) or not expected.strip() or len(expected) < 16:
        st.error('管理者設定が必要です。Streamlit Secrets に16文字以上の app_password を登録してください。')
        st.stop()
        return

    token = st.session_state.get('_auth_token', '')
    if isinstance(token, str) and hmac.compare_digest(token, password_token(expected)):
        return
    # A changed password invalidates old authentication and cached results.
    if '_auth_token' in st.session_state:
        logout(st)

    st.title('株価時系列データ取得')
    st.subheader('ログイン')
    st.caption('利用するにはパスワードを入力してください。')
    remaining = st.session_state.get('_login_locked_until', 0) - time.monotonic()
    if remaining > 0:
        st.warning('連続して認証に失敗しました。30秒後に再度お試しください。')
    elif st.session_state.get('_login_error'):
        st.error('パスワードが違います。')
    with st.form('_login_form', clear_on_submit=True):
        st.text_input('パスワード', type='password', key='_login_password')
        st.form_submit_button('ログイン', type='primary', use_container_width=True,
                              on_click=login_attempt, args=(st, expected))
    st.stop()


def main():
    import streamlit as st

    st.set_page_config(page_title='株価時系列データ取得', layout='centered')
    require_login(st)

    import pandas as pd
    import yfinance as yf

    st.title('株価時系列データ取得')
    st.button('ログアウト', key='_logout', on_click=logout, args=(st,))
    st.caption('日本株 / 過去1年間 / 日足 / CSV 1ファイル')
    st.subheader('銘柄コード（最大16銘柄）')
    st.write('1欄に1銘柄。空欄可。例：8035、6315、285A')
    old = saved_codes(st.query_params.get('codes', ''))
    with st.form('stock_form'):
        left, right = st.columns(2)
        entries = []
        for i in range(LIMIT):
            col = left if i < 8 else right
            with col:
                entries.append(st.text_input(f'{i+1:02d}', value=old[i] if i < len(old) else '',
                                             key=f'code_{i}', placeholder='銘柄コード', max_chars=12))
        remember = st.checkbox('銘柄コードをURLに記憶する', value=bool(old))
        st.caption('チェックして取得または記憶を押すとURLに銘柄コードが入ります。更新されたURLをブックマークしてください。URLを共有すると銘柄リストも共有されます。')
        start = st.form_submit_button('データ取得開始', type='primary', use_container_width=True)
        save_only = st.form_submit_button('銘柄設定のみ保存・解除', use_container_width=True)
    if start or save_only:
        if start:
            st.session_state.pop('result', None)
        try:
            codes = normalize_slots(entries)
            if not codes and start:
                raise ValueError('銘柄コードを1つ以上入力してください。')
        except ValueError as exc:
            st.error(str(exc))
        else:
            if remember and codes:
                st.query_params['codes'] = ','.join(codes)
            elif 'codes' in st.query_params:
                del st.query_params['codes']
            if save_only:
                st.success('銘柄設定をURLに保存しました。' if remember and codes else 'URLの銘柄設定を解除しました。')
            if start:
                if len(codes) != sum(bool(v.strip()) for v in entries):
                    st.info('重複した銘柄コードは1回だけ取得します。')
                bar = st.progress(0, text='取得開始')
                def notify(n, text):
                    bar.progress(n / len(codes), text=text)
                output, failures, warnings, logs = download_all(yf, pd, codes, notify)
                filename, payload = csv_payload(output, failures) if output is not None else (None, None)
                st.session_state['result'] = dict(codes=codes, failures=failures, warnings=warnings,
                    logs=logs, filename=filename, payload=payload, rows=0 if output is None else len(output))
    result = st.session_state.get('result')
    if result:
        st.subheader('取得結果')
        total = len(result['codes'])
        count = total - len(result['failures'])
        st.caption('取得対象: ' + ', '.join(result['codes']))
        if count == total:
            st.success(f'{count}/{total} 銘柄取得完了（{result["rows"]:,} 行）')
        elif count:
            st.warning(f'{count}/{total} 銘柄取得完了（{result["rows"]:,} 行）。一部失敗したため partial ファイルです。')
        else:
            st.error('全銘柄の取得に失敗しました。CSVは作成していません。')
        for code, reason in result['failures']:
            st.error(f'{code}: {reason}')
        for warning in result['warnings']:
            st.warning(warning)
        if result['payload'] is not None:
            st.download_button('CSVダウンロード', data=result['payload'], file_name=result['filename'],
                               mime='text/csv', on_click='ignore', type='primary', use_container_width=True)
            st.caption(result['filename'] + ' / UTF-8 BOM付き')
        with st.expander('取得ログ'):
            st.text('\n'.join(result['logs']))
    st.divider()
    st.caption('データ元：海外版 Yahoo Finance（非公式 yfinance）。個人利用向け。取引時間中は当日の日足が未確定の場合があります。通信制限等で取得できない場合があります。')
    st.caption('CSVはブラウザのダウンロード先に保存されます。同名ファイルの上書き・連番追加はブラウザの設定に依存します。')


if __name__ == '__main__':
    main()
