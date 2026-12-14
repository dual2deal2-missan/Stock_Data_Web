# 株価時系列データ取得ツール Web版

個人利用向けの Streamlit アプリです。Windows・iPhone・Android のブラウザで利用できます（クラウド公開後）。

## 1. スマホでも使えるようにクラウドに配置する

1. ZIPを展開します。
2. https://github.com/ に個人アカウントでログインし、新規の **Private** リポジトリ（例: `stock-data-web`）を作成します。
3. `streamlit_app.py` と `requirements.txt` をリポジトリのルートにアップロードし、Commit changes を押します。READMEは任意です。
4. https://share.streamlit.io/ にログインし、GitHub と連携します。
5. Create app → Yup, I have an app を選択し、リポジトリ、Branch（通常 main）、Main file path（`streamlit_app.py`）を入力します。
6. Advanced settings で Python 3.12 を選択し、Deploy を押します。
7. アプリが起動したら、スマホでアプリのURLを開きます。公開範囲がPrivateであることを設定で確認してください。必要に応じてログインしてください。

Streamlit Community Cloud公式ガイド: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy

## 2. 使い方

- 最大16銘柄を入力します（空欄可、重複は1回のみ、285A等にも対応）。
- 「銘柄コードをURLに記憶する」を選択すると、取得または設定保存時にURLが更新されます。そのURLをブックマークすると再入力不要です。URLにコードが含まれるため共有時は注意してください。チェックを外して設定保存するとURLから削除します。
- 「データ取得開始」を押します。過去1年間の日足を取得します。
- 取得完了後に「CSVダウンロード」を押します。スマホでは通常「ファイル」アプリ等から確認できます。
- CSVをChatGPTにアップロードして分析できます。
- 出力列: Code,Name,Date,Open,High,Low,Close,Volume,AdjClose。テクニカル指標なし。UTF-8 BOM、銘柄コード・日付昇順。
- 一部失敗時は `_partial` 付きファイル、全失敗時は出力なし。日本時間の日付をファイル名に使用します。ブラウザによって同名ファイルは上書きでなく連番になる場合があります。

## 3. PCで試す（任意）

Python 3.14環境が既にある場合、SpyderのIPythonコンソールで以下を実行します。

```python
!py -3.14 -m pip install streamlit
```

ファイルを展開したフォルダーに合わせてパスを書き換えます。

```python
!py -3.14 -m streamlit run "C:/path/to/streamlit_app.py"
```

`yfinance` と `pandas` が未導入の場合は `!py -3.14 -m pip install yfinance pandas` も実行します。ブラウザから localhost:8501 を開いて使用します。ローカル起動だけでは外出先のスマホから利用できません。クラウド配置が必要です。Python 3.14で依存関係が合わない場合は Python 3.12 環境を利用してください。

## 注意事項

- 日本版Yahoo!ファイナンスのページを直接取得するのではなく、海外版Yahoo Financeを非公式ライブラリ yfinance 経由で利用します。Yahooのデータ利用条件に従い、個人利用に限定してください。一般公開・再配布を前提としていません。
- クラウド環境からのアクセスはレート制限などにより失敗する場合があります。回避を保証するものではありません。
- 銘柄名が英語・空欄の場合があります。当日の日足は取引中は未確定の場合があります。
- CSVはセッション内で生成し、サーバーのファイルには保存しません。コードの記憶はURL方式で、ブラウザや端末間の自動同期はしません。
- この配布物はソースコードです。クラウドへの配置・実際のYahoo通信・スマホ上での表示は未検証です。
