# almofti-data

Open datasets used by Almofti (المفتي).

## lajna/collection-1 — فتاوى اللجنة الدائمة، المجموعة الأولى (26 مجلدًا)

- Source text: OpenITI `1450AH`, commit `bbeb24efdbabae8d820bd2a9e2159ac77a30eba0`, file `1450LajnaDaima.Fatawa.Shamela0008381-ara1` (Shamela book 8381; publisher: رئاسة إدارة البحوث العلمية والإفتاء، الرياض).
- `fatawa-full.jsonl`: one record per question/answer (10,084 records, 7,189 fatwa numbers) with volume, page, Shamela page link, section, signatories.
- `rows-*.jsonl`: the same records mapped to the `indexed_fatwas` columns (url, title, question_text, answer_text, attributed_reference).
- `manifest.json`: row counts and an MD5 checksum used to verify the database import.
- `parse_lajna.py`: the parser that produced these files.

Every question/answer line was checked to appear verbatim in the source text. Footnotes (الحواشي) are not present in the source text.
