# Esempi di card e automazioni

Modelli pronti da copiare. Tutti sono **provati** con i test del progetto: ogni modello viene
eseguito sul motore di Home Assistant con dati di prova, quindi funzionano come descritto.

## Come usarli

1. **Trova il nome del dispositivo.** In **Impostazioni → Dispositivi e servizi → Nuvola** apri il
   dispositivo del figlio (per esempio "Nuvola - Marco Rossi"). Il nome nelle entità è la versione
   senza spazi e maiuscole: `marco_rossi`, quindi `sensor.nuvola_marco_rossi_compiti_oggi`.
   Se hai rinominato il dispositivo, controlla gli ID in **Strumenti per sviluppatori → Stati**.
2. **Sostituisci `NOME`** negli esempi con quel nome (`NOME1` e `NOME2` in quelli per più figli).
3. **Aggiungi la card**: nella dashboard, **Modifica → Aggiungi scheda → Manuale**, e incolla il
   contenuto del file.

Il dispositivo **Nuvola - Famiglia** (bacheche) ha entità del tipo
`sensor.nuvola_famiglia_bacheca_documenti_non_letti`: negli esempi non serve cambiarle.

## Le card

| File | Cosa mostra | Serve |
|---|---|---|
| [`compiti.yaml`](compiti.yaml) | Compiti di oggi e **prossima consegna** ("domani", oppure "lunedì 7/12") | niente |
| [`compiti-famiglia.yaml`](compiti-famiglia.yaml) | La prossima consegna di **tutti i figli**, adatta a un tablet o a una TV | niente |
| [`lezioni.yaml`](lezioni.yaml) | Cosa si è fatto in classe oggi, con le ore unite e il servizio mensa nascosto | niente |
| [`voti.yaml`](voti.yaml) | Voti per materia, anche i giudizi della primaria | niente |
| [`pagamenti.yaml`](pagamenti.yaml) | Pagamenti da fare, con i **scaduti** in rosso | niente |
| [`bacheca.yaml`](bacheca.yaml) | Documenti non letti e adesioni in scadenza | niente |
| [`riepilogo.yaml`](riepilogo.yaml) | Colpo d'occhio su un figlio, senza modelli | niente |
| [`mushroom.yaml`](mushroom.yaml) | Chip colorati per compiti, prossima consegna e pagamenti | [Mushroom](https://github.com/piitaya/lovelace-mushroom) |

## Le automazioni

Da incollare in **Impostazioni → Automazioni → Crea → Modifica in YAML**:

| File | Cosa fa |
|---|---|
| [`../automazioni/promemoria-compiti.yaml`](../automazioni/promemoria-compiti.yaml) | Alle 17 ti avvisa se per domani c'è qualcosa da consegnare |
| [`../automazioni/nuovo-voto.yaml`](../automazioni/nuovo-voto.yaml) | Una notifica quando compare un nuovo voto, compito o evento |
| [`../automazioni/nuovo-documento.yaml`](../automazioni/nuovo-documento.yaml) | Una notifica quando compare un nuovo documento in bacheca |
| [`../automazioni/avviso-sciopero.yaml`](../automazioni/avviso-sciopero.yaml) | Ti avvisa quando in bacheca compare un documento non letto con "sciopero" nel titolo |

L'elenco completo di entità e attributi è in [`docs/ENTITA.md`](../../docs/ENTITA.md).

## Hai fatto una card più bella?

Aprila in una [pull request](https://github.com/andker87/Home-Assistant-Nuvola/pulls) o mandala in
una issue, con uno screenshot **senza nomi né dati dei bambini**.
