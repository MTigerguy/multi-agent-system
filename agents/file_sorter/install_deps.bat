@echo off
echo Installing Academic File Sorter dependencies...
echo.

pip install --upgrade pip
pip install PyQt6>=6.4.0
pip install PyPDF2>=3.0.0
pip install pdfplumber>=0.10.0
pip install PyYAML>=6.0
pip install fuzzywuzzy>=0.18.0
pip install python-Levenshtein>=0.21.0
pip install python-dateutil>=2.8.0

echo.
echo Installation complete!
echo.
pause