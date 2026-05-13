@echo off
REM ============================================================
REM 每日定時更新 (Windows 批次檔)
REM
REM 用法：
REM   1. 雙擊本檔可手動執行
REM   2. 加入 Windows 工作排程器即可每日自動執行
REM
REM 排程方法 (Windows 11)：
REM   1. 按 Win → 搜尋「工作排程器」打開
REM   2. 「建立基本工作」→ 命名 (例: 股票系統每日更新)
REM   3. 觸發程序 → 每天，時間填「14:30」(收盤後)
REM   4. 動作 → 啟動程式 → 程式或指令碼 = 本檔路徑
REM      C:\Users\ACER\Documents\Claude\Projects\股票系統project\scripts\run_daily.bat
REM   5. 完成
REM ============================================================

cd /d "%~dp0\.."
echo [%DATE% %TIME%] 開始每日更新

REM 用 Anaconda Python (依你的安裝路徑調整)
"C:\Users\ACER\anaconda3\python.exe" scripts\daily_update.py

echo [%DATE% %TIME%] 完成
exit /b %errorlevel%
