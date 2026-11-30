# Warracker for Home Assistant

Sensors, an all-day calendar and a refresh button for [Warracker](https://github.com/sassanix/Warracker), the self-hosted warranty tracker. Read-only: Home Assistant never writes to Warracker.

## Why this design (light and predictable)

- **One request per cycle**: `GET /api/statistics` already returns the server-computed counters *and* every warranty (`all_warranties`), so counters, next expiration and the calendar all come from a single call.
- **Preferences read once**: the expiring-soon window and the currency symbol come from `/api/auth/preferences` at startup, not on every poll.
- **No extra dependencies**: only `aiohttp`, already provided by Home Assistant.
- **Session handled for you**: the JWT lasts 24h; the coordinator logs in again on the first 401 and never calls `/api/auth/logout` (Warracker's logout deletes *every* session of the account, including the browser one).
- **Coordinator with `always_update=False`**: no state writes when the data has not changed.

## Prerequisites (Warracker side)

1. Warracker **1.0.7 or newer**, reachable from Home Assistant over HTTP(S).
2. An account with **local sign-in**. Instances running `OIDC_ONLY_MODE=true` refuse passwords and cannot use this integration.
3. The account whose warranties you want to see. Warracker data is **per user**: a dedicated account sees only its own warranties.

## Install via HACS (custom repository)

1. HACS → Integrations → ⋮ → Custom repositories → add this repository URL, category Integration.
2. Install, restart Home Assistant, then Settings → Devices & services → Add integration → Warracker.
3. Enter URL, username (or email), password and, for self-signed certificates, turn off "Verify SSL".

Options (Settings → Devices & services → Warracker → Configure):

| Option | Default | Meaning |
| --- | --- | --- |
| Polling interval | 15 min | 5–1440 minutes; warranty data changes rarely |
| Currency code override | empty | ISO code (EUR, USD…) for Total value. Empty derives it from the Warracker currency symbol |
| Include archived in calendar | off | Archived warranties stay out of the calendar by default |

## Entities

One device per account, named `Warracker (<host>)`. Its page shows the Warracker release as software version, read once from the instance's about page.

| Entity | Type | Meaning |
| --- | --- | --- |
| Warranties | sensor | Not archived (Warracker's `total`, which also counts voided ones) |
| Active warranties | sensor | Not expired and not voided; lifetime warranties included |
| Expiring soon | sensor | Inside the account's expiring-soon window (`window_days` attribute) |
| Expired warranties | sensor | Expired, not archived, not voided |
| Archived warranties | sensor | Archived |
| Voided warranties | sensor | Voided and not archived |
| Total value | monetary sensor | Sum in the account's default currency only (as Warracker computes it) |
| Next expiration | date sensor | First upcoming expiry; the next five are in the `warranties` attribute |
| Days to next expiration | duration sensor | Days left, ready for automations |
| Expiring within 90 days | sensor | Sum of Warracker's 90-day timeline |
| Warracker version | sensor | Release of the Warracker server, read once from its about page |
| Expiring soon alert | binary sensor | On while at least one warranty is inside the window |
| Warranties | calendar | One all-day event per expiry (lifetime, archived and voided excluded) |
| Refresh | button | Poll now instead of waiting for the interval |

Example automation: notify when `binary_sensor.warracker_<host>_expiring_soon_alert` turns on, with the `warranties` attribute of `sensor.warracker_<host>_next_expiration` as the list to read.

## Data notes and limits

- Counters are computed by Warracker with the server's date and the account's window: the integration displays them as they are.
- **Total value covers the default currency only** (Warracker issue #192): warranties in other currencies are not converted. Use the override if the symbol mapping picks the wrong ISO code.
- Lifetime warranties have no expiry date: they count as active, but never appear in the calendar or as next expiration.
- Read-only by design: creating or editing warranties stays in the Warracker UI. For instant expiry notifications, Warracker's built-in Apprise support can call a Home Assistant webhook.
- One warning: `GET /api/statistics` runs one query per warranty for serial numbers and tags, so a large database makes each poll heavier. 15 minutes is deliberate.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| "Authentication failed" | Wrong username/password, or the account is inactive |
| "refuses local sign-in (OIDC-only)" | The instance runs OIDC only: use an instance with local login |
| "Too many failed logins" | Warracker blocks a (IP, username) pair for 5 minutes after 10 failures; wait, then retry |
| "Unable to reach Warracker" | URL/port, firewall, or the SSL flag for a self-signed certificate |
| Total value unknown | Unmapped currency symbol: set the ISO code in Options |

## Removal

Settings → Devices & services → Warracker → Delete. The Warracker account is untouched.

## Development

```bash
uv venv -p 3.13
uv pip install pytest-homeassistant-custom-component ruff
pytest tests/ -q
ruff check custom_components tests
```

The Home Assistant test harness targets Linux and macOS; on Windows it needs POSIX shims (`fcntl`, `resource`) and socket blocking must be disabled, which the test conftest does automatically.

---

# Warracker per Home Assistant

Sensori, un calendario giornaliero e un pulsante di aggiornamento per [Warracker](https://github.com/sassanix/Warracker), il gestore di garanzie self-hosted. Sola lettura: Home Assistant non scrive mai su Warracker.

## Perché questo design (leggero e prevedibile)

- **Una richiesta per ciclo**: `GET /api/statistics` restituisce già i contatori calcolati dal server *e* tutte le garanzie (`all_warranties`), quindi contatori, prossima scadenza e calendario arrivano da un'unica chiamata.
- **Preferenze lette una volta**: la finestra "in scadenza" e il simbolo valuta arrivano da `/api/auth/preferences` all'avvio, non a ogni aggiornamento.
- **Nessuna dipendenza extra**: solo `aiohttp`, già fornito da Home Assistant.
- **Sessione gestita da sola**: il JWT dura 24h; il coordinator rifà login al primo 401 e non chiama mai `/api/auth/logout` (il logout di Warracker cancella *tutte* le sessioni dell'account, compresa quella del browser).
- **Coordinator con `always_update=False`**: nessuno stato scritto se i dati non cambiano.

## Prerequisiti (lato Warracker)

1. Warracker **1.0.7 o successivo**, raggiungibile da Home Assistant via HTTP(S).
2. Un account con **accesso locale**. Le istanze con `OIDC_ONLY_MODE=true` rifiutano le password e non possono usare questa integrazione.
3. L'account di cui vuoi vedere le garanzie. I dati di Warracker sono **per utente**: un account dedicato vede solo le proprie garanzie.

## Installazione via HACS (repository personalizzato)

1. HACS → Integrazioni → ⋮ → Repository personalizzati → aggiungi l'URL di questo repository, categoria Integrazione.
2. Installa, riavvia Home Assistant, poi Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Warracker.
3. Inserisci URL, nome utente (o email), password e, per i certificati autofirmati, togli la spunta a "Verifica SSL".

Opzioni (Impostazioni → Dispositivi e servizi → Warracker → Configura):

| Opzione | Default | Significato |
| --- | --- | --- |
| Intervallo di aggiornamento | 15 min | 5–1440 minuti; i dati delle garanzie cambiano raramente |
| Codice valuta manuale | vuoto | Codice ISO (EUR, USD…) per il Valore totale. Vuoto lo ricava dal simbolo valuta di Warracker |
| Includi archiviate nel calendario | no | Le garanzie archiviate restano fuori dal calendario |

## Entità

Un device per account, chiamato `Warracker (<host>)`. La sua pagina mostra la versione di Warracker come versione software, letta una volta dalla pagina about dell'istanza.

| Entità | Tipo | Significato |
| --- | --- | --- |
| Garanzie | sensore | Non archiviate (`total` di Warracker, che conta anche le annullate) |
| Garanzie attive | sensore | Non scadute e non annullate; le garanzie a vita sono incluse |
| In scadenza | sensore | Dentro la finestra dell'account (attributo `window_days`) |
| Garanzie scadute | sensore | Scadute, non archiviate, non annullate |
| Garanzie archiviate | sensore | Archiviate |
| Garanzie annullate | sensore | Annullate e non archiviate |
| Valore totale | sensore monetario | Somma nella sola valuta predefinita dell'account (come la calcola Warracker) |
| Prossima scadenza | sensore data | Prima scadenza futura; le successive cinque sono nell'attributo `warranties` |
| Giorni alla prossima scadenza | sensore durata | Giorni residui, pronto per le automazioni |
| In scadenza entro 90 giorni | sensore | Somma della timeline a 90 giorni di Warracker |
| Versione di Warracker | sensore | Rilascio del server Warracker, letto una volta dalla pagina about |
| Avviso garanzie in scadenza | binary sensor | On finché c'è almeno una garanzia nella finestra |
| Garanzie | calendario | Un evento giornaliero per ogni scadenza (escluse a vita, archiviate e annullate) |
| Aggiorna | pulsante | Aggiorna subito senza aspettare l'intervallo |

Automazione di esempio: notifica quando `binary_sensor.warracker_<host>_expiring_soon_alert` passa a on, leggendo l'attributo `warranties` di `sensor.warracker_<host>_next_expiration`.

## Note sui dati e limiti

- I contatori sono calcolati da Warracker con la data del server e la finestra dell'account: l'integrazione li mostra così come sono.
- **Il valore totale copre solo la valuta predefinita** (issue #192 di Warracker): le garanzie in altre valute non vengono convertite. Usa l'override se la mappa dei simboli sceglie il codice ISO sbagliato.
- Le garanzie a vita non hanno data di scadenza: contano come attive, ma non compaiono mai nel calendario né come prossima scadenza.
- Sola lettura per scelta: creare o modificare garanzie resta nell'interfaccia di Warracker. Per notifiche immediate di scadenza, il supporto Apprise integrato in Warracker può chiamare un webhook di Home Assistant.
- Un avviso: `GET /api/statistics` esegue una query per garanzia per seriali e tag, quindi con un database grande ogni aggiornamento pesa. I 15 minuti sono voluti.

## Risoluzione dei problemi

| Sintomo | Causa e rimedio |
| --- | --- |
| "Autenticazione non riuscita" | Nome utente o password errati, oppure account disattivato |
| "rifiuta l'accesso locale (solo OIDC)" | L'istanza è solo OIDC: serve un'istanza con login locale |
| "Troppi tentativi di accesso falliti" | Warracker blocca la coppia (IP, nome utente) per 5 minuti dopo 10 errori; attendi e riprova |
| "Impossibile raggiungere Warracker" | URL/porta, firewall, oppure l'opzione SSL per un certificato autofirmato |
| Valore totale sconosciuto | Simbolo valuta non mappato: imposta il codice ISO nelle Opzioni |

## Rimozione

Impostazioni → Dispositivi e servizi → Warracker → Elimina. L'account Warracker non viene toccato.

## Sviluppo

```bash
uv venv -p 3.13
uv pip install pytest-homeassistant-custom-component ruff
pytest tests/ -q
ruff check custom_components tests
```

La suite di test di Home Assistant è pensata per Linux e macOS; su Windows servono shim POSIX (`fcntl`, `resource`) e il blocco dei socket va disattivato, cosa che il conftest dei test fa automaticamente.
