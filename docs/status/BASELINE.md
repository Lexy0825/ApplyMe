# Baseline di rollback — 27 novembre 2026

Punto di ripristino creato prima della missione di consolidamento (PDF
brandizzato, revisione finale, test end-to-end, derisk, deploy Pages).

| Cosa | Valore |
| --- | --- |
| Commit | `580f31da47d977ca0d14650d2903f261915ece4d` |
| Tag | `baseline-2026-11-27` |
| Branch | `main` |
| Remoto | `https://github.com/Lexy0825/ApplyMe` (privata) |
| Data | 2026-11-27 |

Il tag è annotato e pushato: `git ls-remote --tags origin` deve mostrare
`refs/tags/baseline-2026-11-27` e la sua forma dereferenziata `^{}` con lo
stesso commit.

## Come tornare indietro

Se il risultato della missione non convince, si torna esattamente a questo
stato. Scegliere **una** delle due modalità.

### 1. Ripristino distruttivo (storia lineare pulita)

```bash
git fetch origin --tags
git checkout main
git reset --hard baseline-2026-11-27
git push --force-with-lease origin main
```

`--force-with-lease` rifiuta il push se qualcun altro ha scritto su `main` nel
frattempo: in quel caso fermarsi e riconciliare a mano.

### 2. Ripristino non distruttivo (consigliato se la storia serve)

```bash
git fetch origin --tags
git revert --no-commit baseline-2026-11-27..main
git commit -m "revert: ripristino al baseline 2026-11-27"
git push origin main
```

In alternativa, da GitHub: **Releases → tag `baseline-2026-11-27` → Create
release**, che rende il punto di ripristino visibile anche al team.

## Cosa è cambiato dopo questo commit

Aggiornare questa sezione a ogni fase della missione, così il rollback resta
comprensibile senza leggere la storia dei commit.

| Fase | Contenuto | Commit |
| --- | --- | --- |
| 0 | Push del lavoro locale, tag di baseline, repo fork del PDF Agent | `f1aee9c` (baseline documentata); tag `baseline-2026-11-27` |
| 1 | `PDF_Agent/` estratto nel repo privato `applyme-pdf-agent` e collegato come submodule | `6fa4cea`; fork taggato `v0.1.0`, poi `v0.2.0`/`v0.2.1` |
| 2 | PDF con template reale, colore di accento e foto | `bcbf018`, `d6ca9e5` |
| 3 | Richiesta di revisione finale con notifica | `e451982` |
| 4 | Test end-to-end con utente demo, correzioni e prove browser | `9d87ad9`, `afdc31e`, `bd3f3c4`, `705025f`, `046e4fd`, `6dfe912`, `36e88a9` |
| 5 | Registro dei rischi (`docs/derisk.md`) | `51cbd16` |
| 6 | Documentazione allineata e stato del lavoro | `bd3f3c4`, `76d56e8`, `fb8a2f4`, `a38c411` |
| 7 | Workflow GitHub Pages e anteprima per il team | — (bloccato: piano GitHub senza Pages per repo privati; workflow non versionato per scope token) |
