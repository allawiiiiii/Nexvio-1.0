# Driftsätta Nexvio

Nexvio körs i Docker på en egen server: databas, backend, frontend och Caddy,
som sköter HTTPS automatiskt. Webbplatsen och API:t ligger på samma adress.

## 1. Skaffa en server

En Linux-server (Ubuntu 24.04) i EU med minst 2 GB minne och 40 GB disk.
Lägg in din SSH-nyckel när servern skapas, så slipper du lösenord.

## 2. Peka domänen mot servern

Hos domänleverantören, för `nexvio.se`:

| Typ | Namn | Värde |
|---|---|---|
| A | `@` | serverns IP-adress |
| A | `www` | serverns IP-adress |

Vänta tills det slagit igenom innan du startar. Annars kan inte Caddy få sitt
HTTPS-certifikat. Kontrollera med `nslookup nexvio.se`.

## 3. Förbered servern

```bash
ssh root@SERVERNS-IP
curl -fsSL https://get.docker.com | sh
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
```

Docker öppnar själv de portar Caddy behöver. Databasen har ingen öppen port.

## 4. Hämta koden

Repot är privat, så servern behöver en egen nyckel med läsrätt:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/nexvio_deploy -N ""
cat ~/.ssh/nexvio_deploy.pub
```

Lägg in den under repot på GitHub: **Settings → Deploy keys → Add deploy key**.
Kryssa inte i skrivrätt. Sedan:

```bash
GIT_SSH_COMMAND="ssh -i ~/.ssh/nexvio_deploy" git clone git@github.com:allawiiiiii/Nexvio-1.0.git /opt/nexvio
cd /opt/nexvio
git config core.sshCommand "ssh -i ~/.ssh/nexvio_deploy"
```

## 5. Inställningar

```bash
cp .env.production.example .env.production
chmod 600 .env.production
nano .env.production
```

Skapa `POSTGRES_PASSWORD` och `SECRET_KEY` med `openssl rand -hex 32`, och fyll i
`OPENAI_API_KEY`. Spara en kopia av filen på en säker plats utanför servern,
till exempel i en lösenordshanterare. Utan `SECRET_KEY` går det inte att läsa
de krypterade Fortnox-nycklarna, och alla blir utloggade.

## 6. Starta

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.production logs -f backend
```

Databasen skapas och uppdateras automatiskt när backend startar.

## 7. Skapa ditt konto

Registreringen är stängd. Samma kommando byter lösenord om kontot redan finns:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production exec backend python -m app.manage_user du@foretag.se "Ditt namn"
```

Nya konton har inget paket, och då är AI-funktionerna låsta. Ge kontot ett paket
med kommandot nedan, och ta bort det igen med `--plan none`:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production exec backend python -m app.manage_user du@foretag.se --plan paid
```

Öppna sedan https://nexvio.se och logga in.

## 8. Säkerhetskopior

Kör varje natt, och skicka dem bort från servern. En kopia på samma server
hjälper inte om servern försvinner.

```bash
crontab -e
```

```cron
30 3 * * * BACKUP_REMOTE=ANVANDARE@STORAGEBOX:nexvio /opt/nexvio/deploy/backup.sh /opt/nexvio/backups >> /var/log/nexvio-backup.log 2>&1
```

Provkör `deploy/backup.sh` en gång direkt. **Testa också en återställning**, så
att du vet att kopiorna går att använda:

```bash
deploy/restore.sh backups/db_XXX.dump backups/uploads_XXX.tar.gz
```

## Uppdatera

```bash
cd /opt/nexvio
deploy/backup.sh
git pull
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

## Om något går fel

| Problem | Gör så här |
|---|---|
| Sidan svarar inte | `docker compose -f docker-compose.prod.yml --env-file .env.production ps` och `logs` |
| Inget HTTPS | Kontrollera DNS (steg 2) och att port 80 och 443 är öppna, se `logs caddy` |
| Glömt lösenord | Kör kommandot i steg 7 |
| Kontrollera backend | `curl https://nexvio.se/api/health` ska svara `{"status":"ok"}` |
