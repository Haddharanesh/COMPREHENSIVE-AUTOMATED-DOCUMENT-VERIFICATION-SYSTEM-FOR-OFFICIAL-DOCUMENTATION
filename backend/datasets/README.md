# Training datasets

## CNN tampering model

Place labelled images here:

- `genuine/` — unmodified document photos
- `manipulated/` — known edited / forged / composite samples

Then train:

```bash
python -m app.ml.train_cnn --genuine-dir datasets/genuine --manipulated-dir datasets/manipulated
```

Do **not** include real personal identity documents in shared repositories. Prefer synthetic or consented, redacted samples.

## Risk classifier CSV (optional)

CSV columns:

`font_score,layout_score,colour_score,texture_score,ela_score,cnn_manipulated_prob,ocr_validation_score,missing_field_ratio,format_fail_flag,date_fail_flag,label`

`label` values: `Low Risk`, `Medium Risk`, `High Risk` (or `0/1/2`).
