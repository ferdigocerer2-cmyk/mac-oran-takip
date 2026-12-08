name: Gunluk Mac ve Oran Cek

on:
  schedule:
    - cron: "30 22 * * *"   # Her gün 22:30 UTC (Türkiye saatiyle 01:30)
  workflow_dispatch:
    inputs:
      target_date:
        description: "Opsiyonel tarih (YYYY-MM-DD), bos birakilirsa dun ve bugun cekilir"
        required: false
        default: ""

permissions:
  contents: write

jobs:
  update-matches:
    runs-on: ubuntu-latest
    steps:
      - name: Depoyu cek
        uses: actions/checkout@v4

      - name: Python kur
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Bagimliliklari yukle
        run: pip install requests

      - name: Mac ve oranlari guncelle
        env:
          API_SPORTS_KEY: ${{ secrets.API_SPORTS_KEY }}
          TARGET_DATE: ${{ inputs.target_date }}
        run: python gunluk_guncelle.py

      - name: Yeni verileri depoya kaydet
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add ham_veri.csv analiz.csv
          if ! git diff --staged --quiet; then
            git commit -m "Otomatik mac ve oran guncellemesi"
            git push
          else
            echo "Eklenecek yeni mac bulunamadi."
          fi
