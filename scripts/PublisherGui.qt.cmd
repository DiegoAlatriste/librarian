:: @echo off 
set SOURCE_DIR=<USE_YOUR_PATH>
set PYTHONPATH=%SOURCE_DIR%
set WORKING_DIR=%SOURCE_DIR%\gui\qt
<PYTHON_PATH_IF_NOT_IN_PATH>\python.exe -m gui.qt.publisher_gui working_dir="%WORKING_DIR%"
@pause
