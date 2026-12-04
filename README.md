# Nexvio

> **AI-driven bokföring för svenska småföretag.** Ladda upp kvitton, fakturor och kontoutdrag. Nexvio läser dem, föreslår bokföringen enligt BAS, matchar mot banken och tar fram moms, rapporter och bokslut.

Nexvio är ett **portfolioprojekt**, inte en lanserad produkt. Jag byggde det mellan juli och november 2026 för att lära mig hur ett riktigt affärssystem hänger ihop, från filuppladdning och AI till bokföringsregler, säkerhet och drift.

<!--
Skärmdumpar: lägg bilderna i docs/screenshots/ och ta bort kommentaren.

![Översikten](docs/screenshots/oversikt.png)
![Granskning av kvitton](docs/screenshots/granskning.png)
![AI-assistenten](docs/screenshots/assistent.png)
-->

| | |
|---|---|
| **Backend** | Python, FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL |
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| **AI** | OpenAI Responses API med function calling |
| **Drift** | Docker Compose, Caddy med automatisk HTTPS, säkerhetskopiering |
| **Omfattning** | ~10 000 rader Python, ~11 000 rader TypeScript, 20 API-moduler, 19 databasmigrationer |

---

## Problemet

Ett litet aktiebolag har för mycket ekonomi för att sköta den på en kvart i månaden, men för lite för att vilja betala en redovisningskonsult för varje kvitto. Det mesta av arbetet är mekaniskt: läsa ett underlag, välja konto, räkna ut moms, hitta betalningen på kontoutdraget. Nexvio automatiserar det mekaniska och lämnar besluten till företagaren.

Grundprincipen: **AI:n föreslår, fasta regler kontrollerar, människan bestämmer.** Allt Nexvio gör går att se, ändra och rätta.

---

## Tekniska höjdpunkter

### En AI-assistent som inte får ändra något på egen hand
Assistenten svarar på frågor om bokföringen genom att anropa verktyg som läser användarens egen data, som verifikationer, underlag, bankrader och momsrapporter. Verktyg som *ändrar* bokföringen körs aldrig direkt. De blir väntande åtgärder som användaren måste bekräfta i gränssnittet. Antalet verktygsrundor och mängden data per svar är begränsade, och varje konto har en AI-kvot per månad.
→ [`app/services/assistant.py`](app/services/assistant.py)

### Automatisk bokföring styrd av regler, inte av AI
AI:n läser underlaget och föreslår konton, men det är fasta regler som avgör vad som är säkert nog att bokföras utan granskning. Ny leverantör, representation, utländsk valuta, möjliga dubbletter och belopp som inte går ihop skickas till granskning. Nexvio minns vilket konto varje leverantör brukar ha, så förslagen blir bättre ju mer som bokförs.
→ [`app/services/documents.py`](app/services/documents.py), [`app/services/bookkeeping.py`](app/services/bookkeeping.py)

### Bokföringsregler i koden
- Varje verifikation valideras: minst två rader, fyrsiffriga BAS-konton och debet lika med kredit.
- Löpnummer i följd per bolag. Importerade verifikationsserier lämnas orörda.
- **Rättelser raderar aldrig**: den gamla verifikationen ligger kvar och en omvänd bokförs, så som bokföringslagen kräver.
- Perioder låses efter inlämnad moms, och då nekas alla ändringar bakåt i tiden.
- Moms enligt deklarationens rutor, inklusive EU-inköp, import, omvänd skattskyldighet och vinstmarginalbeskattning.

→ [`app/services/vat.py`](app/services/vat.py), [`app/services/closing.py`](app/services/closing.py)

### Bankavstämning
Kontoutdrag i PDF tolkas, även Swedbanks format med radbrytningar i texten. Bankraderna matchas mot underlag med tolerans för datumskillnader, och redan importerade rader känns igen så att samma utdrag kan laddas upp igen utan dubbletter.
→ [`app/services/statement_parser.py`](app/services/statement_parser.py), [`app/services/matching.py`](app/services/matching.py)

### Integrationer och standardformat
- **SIE 4**, det svenska standardformatet för bokföringsdata, både import och export.
- **Fortnox** via OAuth 2. `state` är en signerad JWT som skyddar mot CSRF, och åtkomstnycklarna krypteras med Fernet innan de sparas i databasen.

→ [`app/services/sie.py`](app/services/sie.py), [`app/services/fortnox.py`](app/services/fortnox.py)

### Säkerhet och flera användare
- JWT-inloggning och lösenord hashade med Argon2.
- All data är knuten till ett konto och filtreras på det i varje fråga. Försöker man nå någon annans data får man 404, inte 403, så att id:n inte kan gissas fram.
- I produktion är registreringen stängd och API-dokumentationen avstängd. Det finns också dygnsgränser för uppladdningar.

### Bakgrundsbearbetning
Filer tas emot direkt och läses sedan i bakgrunden, tre åt gången, så att användaren kan ladda upp en hel månads kvitton i ett svep. Identiska filer känns igen på sin SHA-256-hash.

---

## Funktioner

- **Underlag:** kvitton och leverantörsfakturor från bild eller PDF, en eller många åt gången
- **Bokföring:** verifikationer enligt BAS, manuella verifikationer, rättelser och låsta perioder
- **Försäljning:** kundfakturor och kreditfakturor
- **Bank:** import av kontoutdrag, matchning, påminnelser om saknade kvitton
- **Moms och rapporter:** momsrapport, resultat- och balansräkning, periodkontroll med skattekalender
- **Bokslut:** guide för lager, avskrivningar, periodiseringar och bolagsskatt, samt utkast till årsredovisning enligt K2 med underlag till INK2
- **AI-assistent:** frågor om bokföringen, och ändringar som användaren bekräftar
- **Responsiv:** fungerar på dator, surfplatta och mobil

---

## Arkitektur

```text
Next.js (frontend/) ──HTTP/JSON──▶ FastAPI (app/)
                                    ├── routers/    tunna API-vägar: inloggning, validering, svar
                                    ├── services/   all affärslogik: bokföring, moms, bokslut, AI, import
                                    └── models.py   SQLAlchemy-modeller ──▶ PostgreSQL
                                                                          (schemat versioneras med Alembic)
```

Routrarna innehåller ingen bokföringslogik. Den ligger i `services/`, så att samma regler används oavsett om en verifikation skapas från ett formulär, en import eller AI-assistenten.

---

## Tester

13 testfiler i [`tests/`](tests/) kontrollerar bokföring, moms, rapporter, bokslut, årsredovisning, rättelser och kontoutdrag **mot handräknade tal**. Varje test får en egen tom databas och gör inga riktiga AI-anrop.

All testdata i [`test_data/`](test_data/) är påhittad och skapas av skript, med en facitfil per uppsättning. Kvittona är medvetet svåra: sneda, mörka, lågupplösta, utan datum, i utländsk valuta och som dubbletter.

```bash
docker compose exec backend python tests/run_all.py
```

---

## Det här skulle jag göra annorlunda

- **Belopp som `Decimal`, inte `float`.** Belopp lagras i dag som flyttal och avrundas vid beräkning. Det fungerar för testerna, men i ett riktigt bokföringssystem ska pengar vara `Numeric` i databasen och `Decimal` i Python.
- **En riktig jobbkö.** Bakgrundsbearbetningen körs i en trådpool i samma process, vilket gör att backend inte kan skalas till flera instanser. Nästa steg vore till exempel Redis med RQ eller Celery.
- **pytest i stället för egna testskript**, och testerna körda automatiskt i GitHub Actions vid varje push.

## Det här saknas

Lön och arbetsgivardeklaration, inlämning av moms, årsredovisning och INK2 direkt från appen, enskild firma, bankkoppling och betalning. Årsredovisningen och INK2 är utkast som inte har granskats av en redovisningskonsult.

---

## Kör lokalt

Du behöver Docker, Node.js och en OpenAI-nyckel.

```bash
cp .env.example .env
```

Fyll i `.env`:

```text
DATABASE_URL=postgresql+psycopg://postgres:postgres@postgres:5432/nexvio
SECRET_KEY=<skapa med kommandot som står i filen>
OPENAI_API_KEY=<din nyckel>
```

Starta backend och databas, och skapa tabellerna:

```bash
docker compose up -d --build
docker compose exec backend alembic upgrade head
```

Starta frontend:

```bash
cd frontend
npm install
npm run dev
```

Skapa ett konto på http://localhost:3000/register och slå på AI-funktionerna för det:

```bash
docker compose exec backend python -m app.manage_user du@example.com --plan paid
```

API-dokumentationen finns på http://localhost:8000/docs. Driftsättning med HTTPS och säkerhetskopior beskrivs i [`deploy/README.md`](deploy/README.md).

---

## Mappar

```text
app/            Backend
  routers/      API-vägar
  services/     Bokföringsregler, moms, rapporter, AI och import
alembic/        Databasmigrationer
frontend/       Webbappen
deploy/         Caddy, säkerhetskopiering, återställning och driftguide
tests/          Tester mot handräknade tal
test_data/      Påhittade kvitton, kontoutdrag och facit
```

---

## Upphovsrätt

© 2026 Ali Erbeia. Alla rättigheter förbehållna.

Koden visas som portfolio. Du får gärna läsa den, men inte kopiera, ändra eller använda den utan tillstånd.
