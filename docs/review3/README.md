# Review 3: mini project report and presentation

| File | What it is |
|---|---|
| `SwaraVeda_Mini_Project_Report.docx` / `.pdf` | Mini project report (BCS586), in the department's report format |
| `SwaraVeda_Review3.pptx` / `.pdf` | Review 3 presentation, on the department's Review 3 template |
| `build_report.js`, `make_report.py` | Report builder (docx-js); `make_report.py` builds it twice so the contents, figure and table lists carry real page numbers |
| `build_ppt.py` | Deck builder: fills the department template's title slide and adds the content slides |
| `assets/` | College logo and app screenshots used by both |

Rebuild:

```
python3 docs/review3/make_report.py docs/review3/SwaraVeda_Mini_Project_Report.docx
python3 docs/review3/build_ppt.py Review_3_Presentation_Template.pptx - docs/review3/SwaraVeda_Review3.pptx
```

Every number comes from the live archive, the test suite or the FLEURS Odia
experiment in `docs/paper/experiments/`. Still to fill in by hand: the names of the
HOD and Principal on the certificate (left as signature lines), and the CO-PO
table (Appendix A) should be checked against the department's official course outcomes.
