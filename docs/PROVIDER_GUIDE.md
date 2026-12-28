# ISTARON INTELLIGENCE — Provider Configuration Guide

ISTARON supports both zero-key deterministic/public OSINT engines and optional authorized commercial/API providers.

## Built-in Zero-Key Engines
- **Google `libphonenumber`**: E.164 validation, country calling code, number type, timezones, and original carrier prefix allocation.
- **ISTARON Luhn & TAC Engine**: 15-digit IMEI Luhn validation and curated model-level TAC specifications.
- **DNS / SPF / DKIM / DMARC (`dnspython`)**: Live mail & domain DNS records.
- **RDAP.org & `crt.sh`**: Public domain registration and Certificate Transparency logs.
- **IP-API / Reverse DNS**: Public ASN, ISP, and estimated network geolocation.
- **Public Social OSINT**: GitHub REST API, Reddit public JSON, and public profile URL reachability.
- **NHTSA vPIC & Razorpay Open IFSC**: ISO 3779 VIN decoding and Indian IFSC bank branch metadata.

## Optional Authorized API Providers (Configure in `/providers` UI or `.env`)
- `NUMVERIFY_API_KEY`: Live carrier & line-type verification.
- `IMEI_API_KEY`: Authorized IMEI blacklist / lost / stolen status lookup.
- `HIBP_API_KEY`: Have I Been Pwned authorized breach-notification check.
- `IPINFO_TOKEN` / `ABUSEIPDB_API_KEY`: Token-based IP intelligence and abuse reputation.
- `VEHICLE_API_KEY`: Regional authorized vehicle status provider.

All API keys entered in the UI are encrypted at rest with Fernet (`AES-128-CBC` + `HMAC-SHA256`) and masked in API responses.
