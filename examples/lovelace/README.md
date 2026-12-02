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

Le immagini usano dati inventati. Le card **standard** funzionano su qualsiasi Home Assistant; per
quelle **Mushroom** installa prima [Mushroom](https://github.com/piitaya/lovelace-mushroom) dal Marketplace (ex HACS).

### Standard

| File | Cosa mostra | Anteprima |
|---|---|---|
| [`scheda-figlio.yaml`](scheda-figlio.yaml) | La scuola di un figlio a colpo d'occhio, con le tessere moderne | <img src="../../docs/img/card/scheda-figlio.png" width="260"> |
| [`compiti.yaml`](compiti.yaml) | Compiti di oggi e **prossima consegna** ("domani", oppure "lunedì 7/12") | <img src="../../docs/img/card/compiti.png" width="260"> |
| [`compiti-assegnati-oggi.yaml`](compiti-assegnati-oggi.yaml) | I compiti **assegnati oggi**, con il giorno di consegna | <img src="../../docs/img/card/compiti-assegnati-oggi.png" width="260"> |
| [`compiti-famiglia.yaml`](compiti-famiglia.yaml) | La prossima consegna di **tutti i figli** | <img src="../../docs/img/card/compiti-famiglia.png" width="260"> |
| [`novita.yaml`](novita.yaml) | L'**ultima novità** di ogni figlio e della bacheca | <img src="../../docs/img/card/novita.png" width="260"> |
| [`lezioni.yaml`](lezioni.yaml) | Cosa si è fatto in classe oggi, con le ore unite e il servizio mensa nascosto | <img src="../../docs/img/card/lezioni.png" width="260"> |
| [`voti.yaml`](voti.yaml) | Voti per materia, anche i giudizi della primaria | <img src="../../docs/img/card/voti.png" width="260"> |
| [`pagamenti.yaml`](pagamenti.yaml) | Pagamenti da fare, con i **scaduti** in rosso | <img src="../../docs/img/card/pagamenti.png" width="260"> |
| [`bacheca.yaml`](bacheca.yaml) | Documenti non letti e adesioni in scadenza | <img src="../../docs/img/card/bacheca.png" width="260"> |
| [`riepilogo.yaml`](riepilogo.yaml) | Colpo d'occhio compatto, senza modelli | <img src="../../docs/img/card/riepilogo.png" width="260"> |

### Mushroom

| File | Cosa mostra | Anteprima |
|---|---|---|
| [`mushroom-famiglia.yaml`](mushroom-famiglia.yaml) | Tutti i figli e la bacheca in una schermata; il campanellino segnala i compiti assegnati oggi | <img src="../../docs/img/card/mushroom-famiglia.png" width="260"> |
| [`mushroom.yaml`](mushroom.yaml) | Un figlio: compiti, prossima consegna e chip per assegnati oggi, ultimo voto e pagamenti | <img src="../../docs/img/card/mushroom.png" width="260"> |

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
