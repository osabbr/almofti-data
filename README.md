# almofti-data

Open datasets used by Almofti (المفتي).

## lajna/collection-1 — فتاوى اللجنة الدائمة، المجموعة الأولى (26 مجلدًا)

- Source text: OpenITI `1450AH`, commit `bbeb24efdbabae8d820bd2a9e2159ac77a30eba0`, file `1450LajnaDaima.Fatawa.Shamela0008381-ara1` (Shamela book 8381; publisher: رئاسة إدارة البحوث العلمية والإفتاء، الرياض).
- `fatawa-full.jsonl`: one record per question/answer (10,084 records, 7,189 fatwa numbers) with volume, page, Shamela page link, section, signatories.
- `rows-*.jsonl`: the same records mapped to the `indexed_fatwas` columns (url, title, question_text, answer_text, attributed_reference).
- `manifest.json`: row counts and an MD5 checksum used to verify the database import.
- `parse_lajna.py`: the parser that produced these files.

Every question/answer line was checked to appear verbatim in the source text. Footnotes (الحواشي) are not present in the source text.

## lajna/collection-2 — فتاوى اللجنة الدائمة، المجموعة الثانية (11 مجلدًا)

- Source text: OpenITI `RAWrabica020000`, commit `1a467d203d4f29d0277879a6147c7170c672f0b7`, file `Sham30K0021772` (Shamela book 21772, pagination matches print, with footnotes).
- `fatawa-full.jsonl`: 4,267 question/answer records from 2,969 fatwa numbers, with volume, page, Shamela page link, section, signatories and footnotes (1,604 records have footnotes).
- `rows-*.jsonl` and `manifest.json`: same layout as collection 1.
- `parse_lajna2.py`: the parser for this collection.
- Continuation questions that the print lists under a previous header carry that header's fatwa number (`fatwa_no_source = header_of_same_fatwa`); 24 units with no stated number keep only volume/page.

Every question/answer line was checked to appear verbatim in the source text.

## uthaymeen — فتاوى الشيخ محمد بن صالح العثيمين

Source text: OpenITI `1425AH`, commit `6d71d2af1be5a49f1db3b52cdda15ea11da569de`.

- `majmu-fatawa/`: مجموع فتاوى ورسائل ابن عثيمين (Shamela 12293, 26 volumes, pagination matches print). 5,863 question/answer records with volume, start/end page and Shamela page id. `attributed_reference` carries volume/page, e.g. `مجموع فتاوى ورسائل ابن عثيمين (18/472-473)`.
- `nur-ala-al-darb/`: فتاوى نور على الدرب (Shamela 2300). 7,446 records. Shamela pages in this book are auto-numbered, so `attributed_reference` is the book title only and the `url` points at the exact Shamela page.
- Shamela page id = source page ordinal − 1 for both books (checked against shamela.ws at the start, middle and end of each book).
- `question_text` drops the narrator's lead-in («سئل فضيلة الشيخ ...:»); the full lead-in is kept in `fatawa-full.jsonl`. Exact duplicate question+answer pairs inside a book were dropped (4 and 16).
- Essays, letters and treatises printed inside the Majmu volumes are not imported: an answer ends at the next question, section heading, «بسم الله الرحمن الرحيم», «رسالة» heading or «* * *» separator.
- `parse_uth.py` (parser), `build_rows.py` (rows, de-duplication, manifest), `verify_uth.py` (verbatim check).

Every answer was checked to be one contiguous, verbatim span of the source text; every question line was checked to appear verbatim in the source.

## fixes/2026-12-05-titles.json

Title fix applied to the database on 2026-12-05 (578 rows). The search pipeline keeps only one fatwa per source domain and title, so repeated titles hid fatwas:
- 243 Permanent Committee rows whose title was the letter preamble («الحمد لله ... فقد اطلعت اللجنة»): the title now starts at the question itself (after «نصه:», «بشأن», «السؤال عن», or «وبعد:»).
- 335 Nur ala al-Darb follow-up rows whose question repeats the earlier question: the title now comes from the follow-up line.
The `rows-*.jsonl` files and manifest checksums above include this fix. `fixes/fix_titles_2026-12-05.py` builds the list.
