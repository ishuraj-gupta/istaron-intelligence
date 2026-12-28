# ISTARON INTELLIGENCE — Testing Documentation

## Backend Test Suite
Run the automated pytest suite covering security headers, Luhn/VIN validation, zero-fabrication OSINT modules, duplicate/conflict detection, Argon2id auth, Fernet key masking, user-level data isolation, and 7-page PDF generation:
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v tests\test_platform.py
```

## Frontend Build & Type Check
```powershell
cd frontend
npm run build
```
