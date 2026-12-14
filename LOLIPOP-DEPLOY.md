# ロリポップへの確認用ページの自動転送

対象は `zhc-preview.html` だけです。本番の `index.html`、`index_e.html`、`.htaccess`、既存画像や動画は書き換え・削除しません。正式公開への切り替えは別途承認後に行います。

## 初回の設定（利用者による非公開設定）

1. ロリポップのユーザー専用ページにあるアカウント情報で、FTPホスト・FTPアカウント・FTPパスワードを確認します。Web管理画面のログインパスワードではなく、FTP用の情報を使います。
2. [GitHubのActions Secrets](https://github.com/noriku/zhc-website/settings/secrets/actions) の **New repository secret** から、次の3件を登録します。

| Name | Secretに入力する内容 |
|---|---|
| `LOLIPOP_FTP_HOST` | ロリポップが指定するFTPホスト名。`ftp://` やパスは付けない |
| `LOLIPOP_FTP_USERNAME` | FTPアカウント |
| `LOLIPOP_FTP_PASSWORD` | FTPパスワード |

パスワードをチャット・リポジトリのファイル・Actionsの入力欄に直接書かないでください。

現在確認した公開フォルダ設定は空欄なので、接続後の初期フォルダ `.` を使います。旧サイトの `index.html` と `index_e.html` が見つからなければ転送を止めます。異なるフォルダが必要と判明した場合だけ、GitHubのActions Variablesに `LOLIPOP_FTP_DIRECTORY` を追加してください。

3. [Lolipop preview のActions画面](https://github.com/noriku/zhc-website/actions/workflows/lolipop-preview.yml) で **Run workflow** を押し、`main` を選んで実行します。Secretsの登録だけでは転送は始まりません。
4. 実行結果で転送と照合の成功を確認し、`http://cliniczhc.info/zhc-preview.html` を開きます。このURLは転送が成功するまでは作成されません。

## 更新時

`main` 上の `zhc-design.html`・医師写真・関連スクリプトを更新すると、自動的に確認用HTMLを作り直して転送します。原稿は変更せず、写真をHTMLに埋め込み、確認用の `noindex` を追加します。`zhc-wireframe.html` はそのままです。

Secretsが不足している場合、Actionsの結果には「接続設定待ち：転送していません」と表示し、サーバーへ接続しません。停止したい場合はこのワークフローを無効化してください。

## 接続方式と検証範囲

- 明示的FTPS（21番ポート）を使用します。証明書を検証し、制御・データ接続の双方を暗号化します。平文FTPや証明書検証の無効化には切り替えません。
- 転送先はスクリプト内で `zhc-preview.html` に固定しています。ミラー同期やサーバーファイルの削除は行いません。
- 転送後に同じファイルを読み戻し、SHA-256で照合します。同名の確認用ファイルがある場合は更新します。
- FTPSの対応状況・証明書・FTPアクセス制限・認証情報の正しさは、初回の実接続で確認する必要があります。接続失敗時に設定を推測して変更しません。
- この構成にはブラウザ上の見た目やメール受信の確認は含まれません。転送成功後に確認用URLで別途検証します。

## 開発時の検証

`python3 -m unittest discover -s tests -v` で、原稿保持・画像埋め込み・noindex・TLS設定・接続先フォルダ確認・転送先制限・転送後の破損検知をネットワーク接続なしで検証します。

ロリポップの本番公開、DNS変更、料金の発生するオプション契約、Google広告の出稿は、このワークフローには含まれません。
