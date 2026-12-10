# Karnataka Public Transport Route Optimization Agent

Interactive route finder and optimization agent covering **Namma Metro** (Purple, Green, Yellow), **BMTC**, **KSRTC**, **NWKRTC**, **KKRTC**, and **Hubballi–Dharwad Chigari BRTS**.

## Run Locally

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000/** in your browser.

## Run Tests

```powershell
python -m pytest -v
```
