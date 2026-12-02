@echo off
chcp 65001 > nul
cd /d "%~dp0"

echo [1/2] GitHub 최신 내역 동기화 중...
git pull

echo [2/2] 게시판 에디터 실행 중... (종료하려면 이 창을 닫거나 Ctrl+C)
python admin.py
if errorlevel 1 (
    py admin.py
)

pause