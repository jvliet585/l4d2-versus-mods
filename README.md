# L4D2 Versus Workshop Mod Manager

Aplicación de escritorio en Python + CustomTkinter para habilitar mods de la Steam Workshop en partidas de **Versus** en Left 4 Dead 2 de forma limpia y reversible.

## Características
- **Detección automática** de la carpeta de Left 4 Dead 2 (y selección manual).
- **Lectura directa de `.vpk`**: muestra título, autor, tamaño y miniatura de cada mod.
- **Activación reversible**: crea `versus_mods/<id>/pak01_dir.vpk` (con *hardlinks* cuando es posible) e inyecta las rutas en `gameinfo.txt` conservando respaldo `gameinfo.txt.bak`.
- **Perfiles / Presets**: guarda y carga combinaciones de mods con un clic.
- **Recuperación tras parches**: detecta si Steam restauró `gameinfo.txt` y ofrece re-aplicar los mods anteriores.
- **Detector de conflictos**: analiza archivos repetidos entre los `.vpk` seleccionados.
- **Alertas de `sv_consistency` / scripts**: etiqueta mods que contienen `scripts/`, `vscripts/` o `models/`.
- **Acceso rápido**: botones para abrir el mod en Steam Workshop, localizar el `.vpk` y lanzar el juego (`steam://rungameid/550`).

## Descarga
- **Descarga directa:** [L4D2_Versus_Mods.exe (v1.0.1)](https://github.com/jvliet585/l4d2-versus-mods/raw/v1.0.1/dist/L4D2_Versus_Mods.exe)
- **Página del Release:** [v1.0.1](https://github.com/jvliet585/l4d2-versus-mods/releases/tag/v1.0.1)

## Compilar el `.exe`
```bat
build.bat
```
El ejecutable se genera en `dist/L4D2_Versus_Mods.exe`.
