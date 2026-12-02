# Fonts for the approved Stitch screens
The approved screens use **Newsreader** (AeroCivic wordmark and headlines) and **Plus Jakarta Sans** (text). Both are SIL Open Font License 1.1 and may be bundled.
This sandbox cannot download files, so they are not in the repository yet. Put these three files here (same origin, allowed by the CSP):
- `Newsreader-Variable.woff2`, `Newsreader-Italic-Variable.woff2` (github.com/productiontype/Newsreader or Google Fonts)
- `PlusJakartaSans-Variable.woff2` (github.com/tokotype/PlusJakartaSans or Google Fonts)
Also add each font's `OFL.txt`. `web/stitch.css` already declares them; until they are present the browser uses close system faces.
