
#"G#270377347556um" | ConvertTo-SecureString -AsPlainText -Force | ConvertFrom-SecureString | Out-File ".\pass_TestUser05.txt"
#
#  # 1. DBリセット（全テーブル削除）
#  .\db\reset_db.ps1
#
#  # 2. テーブル再作成
#  .\db\init_db.ps1
#
 # 1. ファイル一覧取得（固定ファイル名で出力）
  .\Get-SPFileList.ps1 -SiteUrl "https://atg1935.sharepoint.com/sites/30g_00002/" -LibraryName "ドキュメント" -OutputFile ".\Output\30g_00002.json" -PasswordFile ".\pass_TestUser05.txt" -UserName "SharePointTestUser05@atg1935.onmicrosoft.com"

 # 2. データインポート（UPSERTで差分更新、ベクトルデータ保持）
  .\Import-SPDataToDB-Batch.ps1 -JsonFile ".\Output\30g_00002.json"

 # 1. ファイル一覧取得（固定ファイル名で出力）
  .\Get-SPFileList.ps1 -SiteUrl "https://atg1935.sharepoint.com/sites/30g_00012/" -LibraryName "ドキュメント" -OutputFile ".\Output\30g_00002.json" -PasswordFile ".\pass_TestUser05.txt" -UserName "SharePointTestUser05@atg1935.onmicrosoft.com"

 # 2. データインポート（UPSERTで差分更新、ベクトルデータ保持）
  .\Import-SPDataToDB-Batch.ps1 -JsonFile ".\Output\30g_00012.json"
