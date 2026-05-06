# Sugya Source Packet

The sugya workspace is deterministic and AI-ready, but it does not call any AI service.

## Tables

`sugyot`

- `id`
- `title`
- `description`
- `root_ref`
- `tags`
- `created_at`
- `updated_at`

`sugya_sources`

- `id`
- `sugya_id`
- `ref`
- `he_ref`
- `work_title`
- `relation`
- `order_index`
- `added_at`

Supported `relation` values are:

- `root`
- `commentary`
- `sefaria_link`
- `structural_link`
- `nearby`
- `search_hit`
- `manual`

## API

- `GET /api/sugyot`
- `POST /api/sugyot`
- `GET /api/sugyot/{id}`
- `POST /api/sugyot/{id}/sources`
- `DELETE /api/sugyot/{id}/sources/{source_id}`
- `POST /api/sugyot/{id}/export-source-packet`

## Export Shape

Exports are written to:

```text
workspace/sugyot/<id-safe-title>/source_packet.json
```

The packet contains:

```json
{
  "sugya": {},
  "root_ref": "Shulchan Arukh, Orach Chayim 1:1",
  "sources": [
    {
      "ref": "Magen Avraham 1:1",
      "he_ref": "Magen Avraham 1:1",
      "work_title": "Magen Avraham",
      "relation": "commentary",
      "text": "...",
      "text_preview": "..."
    }
  ],
  "notes": [],
  "link_summary": {
    "structural": 1,
    "sefaria_original": 3
  }
}
```

## Why This Matters

The packet gives a future AI layer clean, bounded context:

- exact refs
- display titles
- source text
- notes attached to refs
- link-status counts
- deterministic source ordering

No embeddings or AI-generated links are created in this stage.
