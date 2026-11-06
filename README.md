# Nexvio

> **Bokföring och redovisning för svenska småföretag, med AI som gör det manuella arbetet.**

Nexvio är till för företagare som vill sköta sin ekonomi själva, utan att betala tusentals kronor till en redovisningskonsult för löpande arbete. Du laddar upp kvitton, fakturor och kontoutdrag. Nexvio läser dem, föreslår bokföringen, matchar mot banken och visar vad du behöver ta ställning till.

Företagaren har alltid ansvaret och kan se, ändra och rätta allt som Nexvio gör.

> Nexvio kan på sikt ersätta en **redovisningskonsult**. Om ett bolag enligt lag måste ha en **revisor** ersätter Nexvio inte den.

## Status

Nexvio är i **testversion** och är inte redo för kunder. Fokus är aktiebolag.

Funktionerna nedan är testade med påhittad data. Test med riktig bokföring, riktiga kontoutdrag och granskning av en redovisningskonsult återstår. Årsredovisningen och INK2 är utkast och underlag som inte är granskade och inte kan skickas in från Nexvio, så Nexvio kan inte ersätta en konsult helt.

## Vad Nexvio gör i dag

**Underlag och AI**
- Läser kvitton och leverantörsfakturor från bild eller PDF, en eller många åt gången
- Föreslår konton och minns vilket konto varje leverantör brukar ha
- Flaggar det som är osäkert, till exempel ny leverantör, representation, utländsk valuta och möjliga dubbletter
- Bokför säkra köp automatiskt, om användaren har valt det
- AI-assistent som svarar på frågor om bokföringen och kan göra ändringar efter bekräftelse

**Bokföring**
- Verifikationer med löpnummer enligt BAS-kontoplanen
- Manuella verifikationer
- Rättelser där den gamla verifikationen ligger kvar och en omvänd bokförs
- Låsta perioder efter inlämnad moms
- Import och export av SIE 4

**Bank och fakturor**
- Läser kontoutdrag och matchar bankrader mot underlag, med hänsyn till att datum kan skilja
- Påminner om köp som saknar kvitto och om nytt kontoutdrag
- Kundfakturor och kreditfakturor

**Moms och rapporter**
- Momsrapport med rutorna i momsdeklarationen, inklusive EU-inköp, import och omvänd moms
- Resultat- och balansräkning
- Kontroll av en period med bankavstämning, och en kalender med viktiga datum
- Bokslutsguide med lager, avskrivningar, periodiseringar, bolagsskatt och årets resultat
- Utkast till årsredovisning enligt K2, med underlag till INK2

**Övrigt**
- Fungerar på dator och mobil
- Import från Fortnox via SIE, och en koppling mot Fortnox API som ännu inte är testad mot ett riktigt konto

## Det här saknas

Ungefärlig ordning:

1. Konsultgranskning av bokslutet, och inlämning av årsredovisning och INK2 från Nexvio
2. Periodiseringsfonder och fler skattemässiga justeringar
3. Lön och arbetsgivardeklaration
4. Färdig momsfil och stöd för skattekontot
5. Adress för kvitton, påminnelser via mejl och sökning i mejlen
6. Enskild firma, glömt lösenord via e-post och betalning för paket
7. Bankkoppling, som långsiktigt mål

Före öppen lansering behövs också e-postverifiering, bot-skydd, avtal och integritetspolicy samt juridisk granskning.

## Bra att veta

- **OpenAI:** bilder och texter från underlag, bokföringsförslag och frågor till assistenten skickas till OpenAI.
- **Paket:** nya konton har inget paket, och då är AI-funktionerna låsta. Paket sätts för hand tills betalning finns.
- **Arkivering:** underlag ska sparas i sju år, så säkerhetskopior måste skickas bort från servern.
- **Testdata:** allt i `test_data/` är påhittat.

## Teknik

| Del | Teknik |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy, Alembic |
| Databas | PostgreSQL |
| Frontend | Next.js, React, Tailwind |
| AI | OpenAI Responses API |
| Drift | Docker Compose och Caddy med automatisk HTTPS |

## Mappar

```text
app/            Backend
  routers/      API-vägar
  services/     Bokföringsregler, moms, rapporter, AI och import
alembic/        Databasändringar
frontend/       Webbappen
deploy/         Driftguide, Caddy, säkerhetskopiering och återställning
test_data/      Påhittade kvitton, kontoutdrag och facit
```

## Kör lokalt

Du behöver Docker och Node.js.

**1. Skapa inställningsfilen:**

```bash
cp .env.example .env
```

Fyll i `.env`. Docker-databasen använder:

```text
DATABASE_URL=postgresql+psycopg://postgres:postgres@postgres:5432/nexvio
```

Skapa `SECRET_KEY` med kommandot som står i filen och lägg in din `OPENAI_API_KEY`. Lägg aldrig `.env` i Git.

**2. Starta backend och databas:**

```bash
docker compose up -d --build
```

**3. Skapa databastabellerna:**

```bash
docker compose exec backend alembic upgrade head
```

**4. Starta frontend:**

```bash
cd frontend
npm install
npm run dev
```

**5. Skapa ett konto** på http://localhost:3000/register och öppna AI-funktionerna:

```bash
docker compose exec backend python -m app.manage_user du@example.com --plan paid
```

API-dokumentationen finns på http://localhost:8000/docs.

## Tester

Testerna i `tests/` kontrollerar bokföring, moms, rapporter, bokslut och kontoutdrag mot handräknade tal. Varje test får en egen tom databas och gör inga riktiga AI-anrop.

```bash
docker compose exec backend python tests/run_all.py
```

Kör dem före varje push. Skripten `test_*.py` i projektets rot är äldre och används inte längre.

## Hantera konton

Kommandona körs med `docker compose exec backend` före, och med produktionsfilerna på servern.

| Vad | Kommando |
|---|---|
| Skapa konto eller byta lösenord | `python -m app.manage_user du@example.com "Ditt namn"` |
| Ge paket | `python -m app.manage_user du@example.com --plan paid` |
| Ta bort paket | `python -m app.manage_user du@example.com --plan none` |

## Drift

Se [deploy/README.md](deploy/README.md) för server, HTTPS, säkerhetskopior, återställning och uppdateringar.

I produktion är registreringen stängd som standard, så konton skapas med kommandona ovan.
