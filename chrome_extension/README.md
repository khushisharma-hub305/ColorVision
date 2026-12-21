# Chrome extension: Colorblind Screen Filter

## What it does
Adds Protanopia, Deuteranopia, Hybrid, and Reset controls to the Chrome toolbar. The filter is applied to the currently open webpage.

## Important limitation
A Chrome extension cannot change the entire Windows laptop display or other desktop applications. This extension affects only the current webpage in Chrome. It may not run on Chrome internal pages such as `chrome://settings`, the Chrome Web Store, or some protected pages.

The color matrices are approximate visual filters, not a diagnosis tool and not a clinically validated representation of every person's color perception.

## Install in Chrome
1. Extract the project ZIP.
2. Open Chrome and visit `chrome://extensions`.
3. Turn on **Developer mode**.
4. Click **Load unpacked**.
5. Select this project's `chrome_extension` folder (the folder containing `manifest.json`).
6. Pin **Colorblind Screen Filter** from the Extensions menu.
7. Open a normal website, click the extension icon, and choose a filter.
8. Choose **Reset** to remove the filter.

## Project structure
```text
CorrectColorBlindness-main/
├── app.py
├── recolor.py
├── templates/
├── static/
└── chrome_extension/
    ├── manifest.json
    ├── popup.html
    ├── popup.js
    └── README.md
```
