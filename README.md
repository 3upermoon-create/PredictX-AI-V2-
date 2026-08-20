# PredictX AI Version 2

Flask football + basketball prediction website.

## Features
- Home
- Live matches API endpoints
- Football
- Basketball
- Predictions database
- Payment reference submission
- Admin dashboard
- WhatsApp button
- Responsive mobile UI
- SQLite database

## Run
1. Install Python.
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env`
4. Put your API keys in `.env`
5. Change the admin username/password.
6. Run `python app.py`
7. Open `http://127.0.0.1:5000`

## Live APIs
The live page uses API-Sports style endpoints. If keys are empty, it shows no live API data.

## Payment
The included payment page is a manual verification workflow. Replace the placeholder payment details with your real business details. It does NOT automatically move money or verify payments.

## Production
Use a production WSGI server, HTTPS, a strong secret, and a real database/payment provider before accepting real customers.
