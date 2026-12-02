# Exact manual capture: Lakeland and Orlando (harder retrieval cases)

Why manual: the build sandbox cannot download from the web and your computer's Linux workspace cannot start (low disk space), so someone must export these files in a normal browser. I opened both Municode sites in the app's browser on 2026-11-23 and recorded what they show; I did **not** complete a download, so the click path for exporting below is what the pages offered, not a tested recipe. If a step differs, use the fallback and write down what you did.

Do not write any gold labels while capturing. Capture first; label later from the files.

## What I saw on the official pages (2026-11-23)
| City | Official URL | Shown on the page |
|---|---|---|
| Lakeland | https://library.municode.com/fl/lakeland/codes/land_development_code (the city page https://lakelandgov.net/departments/community-economic-development/land-development-code/ links to it) | "Version: Mar 27, 2026 (current)"; Supplement 7; "Codified through Ordinance No. 6127, enacted December 15, 2025"; a notice that the site "may not reflect the most current legislation adopted". Articles 1–13 listed. |
| Orlando | https://library.municode.com/fl/orlando/codes/code_of_ordinances | "Version: Oct 7, 2026 (current)". Subtitle B is the Land Development Code starting at Chapter 58. Chapter 8 (Aviation) and Chapter 42 (Noise) are separate chapters in Subtitle A. |

The Municode page also shows a "Print or Download Table of Contents" control and a small printer icon beside the top table-of-contents entry.

## Steps (Lakeland)
1. Open the Municode URL above. Write down: the "Version" line, the supplement number, the "Codified through" line, and the time you captured it.
2. Capture these articles (Municode names): **Article 1** Introduction and Use of This Code; **Article 2** Use Standards (includes the use tables and Master Use List); **Article 4** General Site Development Standards; **Article 5** Standards for Specific Uses; **Article 12** Administration and Enforcement (approval procedures); **Article 13** Nonconformities. Definitions may sit in Article 1 or a separate section: search the code for "definitions" and capture whatever section holds them. Also capture the "Supplement History Table" page.
3. Export method, first choice: expand the article, use the printer icon / "Print or Download" control, select the whole article, and choose the PDF or print-to-PDF option. Fallback: open the article, use the browser's File > Print > Save as PDF, one file per article.
4. Name files `lakeland_art01.pdf`, `lakeland_art02.pdf`, and so on. Open each file and check the first and last page against the article on screen (to confirm nothing was cut off).
5. For every file record: URL, capture date/time, Version line, page count. Anything missing: write "NOT CAPTURED: <section>".

## Steps (Orlando)
1. Open the Orlando Municode URL. Record the Version line (Oct 7, 2026 at capture) and the time.
2. Expand "Subtitle B - Land Development Code". Capture **Chapter 58** (district regulations and the Table of Allowable Uses; the section "58.200" and the table titled Figure 2 are the key places), and the chapters that hold the approval procedures and definitions. From ordinance text I saw, **Chapter 65** holds procedures and **Chapter 66** holds definitions, but confirm in the table of contents because I inferred this. Also capture **Chapter 8 (Aviation)** and **Chapter 42 (Noise)** from Subtitle A.
3. Same export method as Lakeland. Name files `orlando_ch58.pdf`, `orlando_ch65.pdf`, `orlando_ch66.pdf`, `orlando_ch08.pdf`, `orlando_ch42.pdf`.
4. Pending changes: open https://orlando.gov/Planning and note whether proposed Land Development Code amendments touch aviation uses. Record them as "pending, not in effect"; do not mix them into the corpus.
5. Orlando's code assigns an unlisted use to the most similar listed use (seen on a mirror, not yet read in the official text). If the official text confirms this, "not found" does not mean "not permitted". Record the section number where you read it.

## After capture
Put the files in `corpus/`, add one entry per file to `SOURCES.json` (use a `file:///` URL for hand-exported files; the capture script will hash and date them), then run ingest. Leave `coverage_verified` false until a person has confirmed that the required parts are all present. Use the tables in the original PDF, not extracted text.

## Third-party mirrors
Zoneomics copies of both codes exist. They are leads for finding where things are, not sources, and must not enter the corpus.

## Palm Beach (already captured)
`pbc_article4.pdf`, SHA-256 `3fc0558093bac76116300bdb84c07757b0404c5d77a118f5dc360b72feb2b951`, 207 pages, Supplement 32 (printed 10/25). Source https://pbc.gov/uldc/pdf/Article4.pdf. A copy is also on your Desktop as `Article4.pdf`.
