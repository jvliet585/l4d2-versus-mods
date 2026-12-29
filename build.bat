@echo off
pyinstaller --noconfirm --onefile --windowed --name "L4D2_Versus_Mods" --icon "assets/app_icon.ico" --add-data "assets/app_icon.ico;assets" --collect-all customtkinter main.py
pause
