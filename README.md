# Selene Machine

Groen fosforscherm voor de Selene Machine. Deze laptop toont het scherm van het decor: een terminal die opstart, een oscilloscoop en een hartslagmonitor. Alle modes delen dezelfde buis, met optionele bolle vervorming, een verlies van verticale sync en een uitzet-animatie naar een lijn. Het glas blijft donkergroen waar geen tekst of lijn staat. Bij uitzetten wordt het zwart.

TouchDesigner maakt het netwerk zelf aan. Het `.toe`-bestand ontstaat op de Windows-laptop, in deze map.

## Openen op de laptop

1. Zet deze map op de laptop, bijvoorbeeld `Documenten\SeleneMachine`.
2. Open TouchDesigner en kies **File > New**.
3. Kies **File > Save As** en sla het project op **in deze map** als `selene.toe`.
4. Open de Textport met Alt+T.
5. Plak deze regel en druk op Enter:

```python
exec(open(project.folder + '/scripts/build_selene.py', encoding='utf-8').read())
```

6. Als de Textport `Netwerk staat in /project1/selene` toont, sla het project opnieuw op.
7. Selecteer `/project1/selene` en klik **Open screen**, of druk op **O**. Het venster gaat naar het externe scherm, zonder randen. Het beeld van 1024×768 vult de hoogte en staat tegen de linkerkant. Rechts blijft een zwarte strook. Windows blijft op 1920×1080. TouchDesigner Non-Commercial rekent het samengestelde beeld tot maximaal 1280×1280; het venster schaalt dat daarna naar het scherm.

Het bouwscript mag opnieuw gedraaid worden. Het vervangt `/project1/selene` en laat de rest van het project staan.

De timeline moet spelen. Staat die op pauze, dan beweegt het beeld niet.

## Modes en toetsen

| Toets | Actie |
| --- | --- |
| 1 | Terminal, start de boot opnieuw. Eerst staat SELENE MACHINE groot, daarna komt de tekst |
| 2 | Oscilloscoop |
| 3 | Hartslagmonitor |
| [ en ] | Vorige en volgende song uit de playlist |
| B | Bol glas aan of uit. De mate staat op de component bij **Barrel amount** |
| R | Verticale sync kwijt: het beeld hapert, zakt weg en een syncbalk loopt door het beeld |
| P | Scherm uit of aan, met de lijn-animatie. Bij aanzetten in de terminal komt eerst de titel |
| K | Kick. De hartslagmonitor tekent een vlakke lijn en wijkt alleen uit bij een kick, met een korte ECG-vorm |
| N | Snare, korte flits |
| A | Wissel tussen testsignaal en audio-ingang |
| O | Open het schermvenster op het externe scherm |

Dezelfde bediening staat als parameters op `/project1/selene`. **Barrel amount** bepaalt hoe bol het glas staat. `0` is vlak, `0.10` is de standaard, hoger is boller.

## Playlist

`playlists/selene.json` hoort bij een show. Voor een andere show kopieer je het bestand, pas je de songs aan, en zet je op de component het veld **Playlist file** naar dat bestand.

Elke song heeft:

- `id` en `title`
- `mode`: `terminal`, `scope` of `heartbeat`
- `barrel` en `roll`: `true` of `false`

Een kapotte playlist stopt de show niet. De vorige lijst blijft actief, of de interne lijst als er nog niets geladen was. Het bestand wordt opnieuw gelezen als het op schijf verandert.

## Audio

De oscilloscoop start op een testsignaal. Zo kan het scherm al lopen voordat er een kabel hangt.

Voor de echte ingang:

1. Kies op `/project1/selene/audio/device` het Windows-apparaat.
2. Zet **Audio source** op **Audio device**, of druk op A.

Valt de ingang weg, dan schakelt de scoop terug naar het testsignaal.

## OSC

De laptop luistert op UDP-poort **9000**. Windows Firewall moet die poort toelaten voor TouchDesigner. De poort staat ook op de component.

| Adres | Waarde |
| --- | --- |
| `/selene/mode` | `terminal`, `scope` of `heartbeat` |
| `/selene/song` | song-id, titel, of index vanaf 0 |
| `/selene/next` | volgende song |
| `/selene/prev` | vorige song |
| `/selene/kick` | trigger, of `1`. Twee kicks kort na elkaar worden een zachte en een sterkere ECG-uitslag |
| `/selene/snare` | trigger, of `1` |
| `/selene/fx/barrel` | `1` of `0` |
| `/selene/fx/roll` | `1` of `0` |
| `/selene/power` | `1` of `0` |
| `/selene/audio` | `test` of `device` |

Onbekende berichten worden genegeerd. Het scherm blijft dan in de laatste mode doorlopen.

## Wat er nog niet in zit

Radar, motoren, actuatoren en indicatorlichten komen later. De OSC-adressen hierboven zijn het haakje voor de show brain.

## Als het bouwen mislukt

Kopieer de fout uit de Textport. Veelvoorkomende oorzaken:

- het `.toe`-bestand staat niet in deze map
- TouchDesigner is ouder dan de 2022-serie, waardoor GLSL 4.60 ontbreekt
- een operatorparameter heet in die build anders; de Textport meldt dan `parameter ontbreekt`
