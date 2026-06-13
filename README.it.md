# Light Manager — Automazione luci basata sull'area

[![hacs_badge](https://img.shields.io/badge/HACS-Integration-41BDF5.svg)](https://github.com/hacs/integration)

Un'**integrazione personalizzata** autonoma per Home Assistant che gestisce
l'automazione delle luci basata sull'area, guidata dai sensori, interamente in
Python asincrono — configurata al 100 % dall'interfaccia. Ogni area diventa un
dispositivo virtuale che espone una luce controllore, sensori diagnostici, numeri
regolabili a runtime e un pulsante, oltre a una card Lovelace inclusa
(auto-registrata, in cinque lingue).

Punta al livello **Platinum** della Integration Quality Scale e alla piena conformità **HACS**.

## Funzionalità

- Accensione/spegnimento automatico con soglia di movimento + luminosità e
  **attenuazione di avviso** configurabile prima dello spegnimento, oltre allo
  **spegnimento naturale per lux** con isteresi.
- Rilevamento dell'**override da interruttore fisico** (una pressione = temporaneo,
  doppia = permanente), distinto dalle azioni di app/automazione tramite il contesto evento.
- **Profili di luminosità normale / soft** per fascia oraria o entità helper, con
  attuatori soft alternativi opzionali.
- **Failsafe** (spegnimento di sicurezza) e **fallback senza movimento** per sensori
  di presenza bloccati.
- **Modalità sospensione** per congelare l'automazione durante le scene.
- **Timeout adattivo** che estende il timeout di presenza nelle aree ad alto traffico
  e si rilassa automaticamente.
- **Card Lovelace** inclusa — indicatore di modalità, icone di stato, barra timer e
  popup impostazioni — in EN / IT / FR / ES / DE.

## Requisiti

- Home Assistant **≥ 2025.1**
- Nessuna dipendenza di terze parti (`requirements: []`).

## Installazione

### HACS (consigliata)

1. HACS → ⋮ → **Repository personalizzati** → aggiungi questo repo, categoria **Integration**.
2. Installa **Light Manager**, poi **riavvia** Home Assistant.
3. **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → "Light Manager"**.

### Manuale

1. Copia `custom_components/lightmanager/` in `<config>/custom_components/`.
2. Riavvia Home Assistant e aggiungi l'integrazione dall'interfaccia.

Non è richiesto YAML né **alcuna registrazione manuale della risorsa card** (FR-054 / FR-058).

## Configurazione

Il flusso di configurazione in 5 passi (e il corrispondente flusso opzioni per la riconfigurazione):

| Passo | Campi |
|-------|-------|
| Area | `area_id`, `name` visualizzato |
| Sensori | `motion_sensors` (≥1), `occupancy_sensor`, `lux_sensor` |
| Attuatori | `bulbs`, `relay`, `soft_bulbs`, `soft_relay`, `monitored_switch`, `suspend_entity` (≥1 attuatore) |
| Tempi | soglie e timeout (vedi sotto) |
| Profili | `profile_mode` (time/entity), livelli di luminosità, finestra/entità soft, parametri adattivi |

### Parametri a runtime (esposti anche come entità number)

| Parametro | Predefinito | Intervallo |
|-----------|-------------|------------|
| `lux_threshold` | 50 | 0–10000 |
| `lux_hysteresis_pct` | 10 | 0–100 |
| `lux_hysteresis_time` | 5 | 0–300 s |
| `normal_brightness` | 255 | 1–255 |
| `soft_brightness` | 64 | 1–255 |
| `occupancy_timeout` | 300 | 0–86400 s |
| `warning_dim_pct` | 30 | 1–100 |
| `warning_dim_duration` | 10 | 0–600 s |
| `failsafe_timeout` | 7200 | 0–86400 s |
| `no_motion_timeout` | 1800 | 0 = off |
| `temp_override_timeout` | 0 | 0 = mai |
| `perm_override_timeout` | 3600 | 0 = mai |
| `click_time_window` | 1.5 | 0.5–10 s |
| `adaptive_window` | 3600 | 0–86400 s |
| `adaptive_threshold` | 5 | 0–100 |
| `adaptive_multiplier` | 1.5 | 1.0–10.0 |
| `adaptive_max_factor` | 4.0 | 1.0–20.0 |

## La card Lovelace

```yaml
type: custom:lightmanager-card
entity: light.soggiorno_controller
icon_main: mdi:lightbulb       # opzionale, icona profilo normale
icon_soft: mdi:weather-night   # opzionale, icona profilo soft
```

La card mostra il nome dell'area, la modalità (Inattivo / Automatico / Avviso / Manuale /
Override / Sospeso), le icone di stato movimento/presenza/lux (clic → more-info dell'entità
sorgente) e una barra timer; il pulsante ⚙ apre un popup impostazioni per regolare ogni
parametro a runtime.

## Azioni

### `lightmanager.set_lux_threshold`

Imposta il `lux_threshold` di un'area sulla **lettura attuale** del suo sensore lux.

```yaml
action: lightmanager.set_lux_threshold
target:
  entity_id: light.soggiorno_controller
```

Genera un errore di validazione se il sensore lux non è disponibile. Lo stesso comportamento
è disponibile tramite il pulsante **"Imposta soglia lux dal sensore"** dell'area.

## Modello di aggiornamento dati

Completamente guidato dagli eventi (nessun polling): il motore reagisce agli eventi di
cambio stato di HA dalle entità sorgente configurate e pianifica i timer tramite gli helper
asincroni degli eventi.

## Supportato / non supportato

- **Supportato**: qualsiasi `binary_sensor` (movimento/presenza), `sensor` di illuminamento,
  `light`, `switch` come relè ed entità di sospensione `input_boolean`/`binary_sensor`.
- **Non supportato**: aree senza attuatori (rifiutate in fase di configurazione); controllo
  colore per lampadina (la card controlla solo la luminosità).

## Limitazioni note

- Il layout della card su mobile è solo quello del contenitore card standard di HA.
- La classificazione fisico/automazione/UI si basa sul contesto evento di HA (`user_id`/`parent_id`).

## Risoluzione dei problemi

- **Entità *non disponibili***: una sorgente richiesta (movimento/presenza/lux) non è
  disponibile — l'integrazione la tratta come inattiva e registra una volta; viene creato un
  problema di riparazione se una sorgente viene rimossa definitivamente.
- **Card non trovata**: assicurati di aver riavviato HA dopo l'installazione; la card si
  auto-registra.

## Rimozione

**Impostazioni → Dispositivi e servizi → Light Manager → ⋮ → Elimina.** Tutte le entità, i
timer, i listener e lo stato persistito vengono rimossi e la risorsa card viene deregistrata.

## Sviluppo

```bash
ruff check custom_components/lightmanager
mypy custom_components/lightmanager --strict
pytest tests/ --cov=custom_components/lightmanager --cov-report=term-missing
```

## Licenza

MIT — vedi [LICENSE](LICENSE).
