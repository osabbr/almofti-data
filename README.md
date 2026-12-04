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
