.PHONY: build

build:
	pyinstaller --noconsole --onefile main.py --add-data "images;images"  --add-data "data;data" --icon=ico_cut.png --collect-data uiautomator2
	cp ./dist/main.exe ./
