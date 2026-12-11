# Reply templates

*Draft replies built by Make for cancel and uphold routes. A person approves, edits or rejects every draft. Human-review cases have no template: the agent writes the reply.*

## How a draft is built

Each draft is put together from blocks, in the language Claude detected (`de` or `en`):

| Route | Blocks, in order |
|---|---|
| Cancel | Greeting → Opening → Cancel finding (for the ground that matched) → Cancel closing → Sign-off |
| Uphold, one ground | Greeting → Opening → Uphold finding → Uphold closing → Sign-off |
| Uphold, several grounds | Greeting → Opening → Several-grounds intro → one Uphold finding per ground, as a list → Uphold closing → Sign-off |

A cancel draft from a combination case uses only the matching ground. The other grounds are shown to the agent in the `cases` sheet, not in the reply.

## Placeholders

| Placeholder | Source | Format DE / EN |
|---|---|---|
| `{charge_ref}` | `charges` | as stored |
| `{plate}` | `charges` | as stored |
| `{site}` | `charges` | as stored |
| `{charge_date}` | `charges.charge_datetime` | `04.11.2026` / `4 November 2026` |
| `{charge_time}` | `charges.charge_datetime` | `15:10` / `15:10` |
| `{permit_valid_from}`, `{permit_valid_to}` | matching `permits` row | date as above |
| `{payment_start}`, `{payment_end}` | matching `payments` row | time as above |
| `{minutes_over}` | charge time minus payment end, in whole minutes | number |

## Blocks: English

**Greeting**
> Dear Sir or Madam,

**Opening**
> Thank you for your objection to parking charge {charge_ref} for vehicle {plate} at {site} on {charge_date} at {charge_time}.

**Cancel findings**
- `PERMIT`: We have checked our records and found a permit for this vehicle at {site}, valid from {permit_valid_from} to {permit_valid_to}.
- `PAID`: We have checked our records and found a payment for this vehicle at {site} from {payment_start} to {payment_end}, which covers the time of the charge.
- `GRACE`: Your paid parking ended at {payment_end}, {minutes_over} minutes before the charge was issued. This is within our grace period of 10 minutes.

**Cancel closing**
> We have therefore cancelled the charge. You do not need to do anything further.

**Uphold findings**
- `PERMIT`: We have checked our permit records and found no permit for this vehicle valid at {site} on {charge_date}.
- `PAID`: We have checked our payment records and found no payment for this vehicle at {site} covering {charge_time} on {charge_date}.
- `GRACE`: Our grace period is 10 minutes after paid parking ends. We found no payment for this vehicle at {site} that ended within the 10 minutes before the charge was issued.

**Several-grounds intro**
> You gave more than one reason. We have checked each of them:

**Uphold closing**
> The charge therefore remains in place. If you have evidence we have not seen, such as a copy of your permit or your payment confirmation, please reply to this message within 28 days and we will review your case again.

**Sign-off**
> Kind regards
> Parking Services Team

## Blocks: German

**Greeting**
> Sehr geehrte Damen und Herren,

**Opening**
> vielen Dank für Ihren Einspruch gegen die Zahlungsaufforderung {charge_ref} für das Fahrzeug {plate} auf dem Parkplatz {site} am {charge_date} um {charge_time} Uhr.

**Cancel findings**
- `PERMIT`: Wir haben unsere Unterlagen geprüft und für dieses Fahrzeug eine Parkberechtigung für {site} gefunden, gültig vom {permit_valid_from} bis zum {permit_valid_to}.
- `PAID`: Wir haben unsere Unterlagen geprüft und für dieses Fahrzeug eine Zahlung für {site} von {payment_start} bis {payment_end} Uhr gefunden, die den Zeitpunkt der Kontrolle abdeckt.
- `GRACE`: Ihre bezahlte Parkzeit endete um {payment_end} Uhr, {minutes_over} Minuten vor der Kontrolle. Das liegt innerhalb unserer Kulanzzeit von 10 Minuten.

**Cancel closing**
> Wir haben die Zahlungsaufforderung daher storniert. Sie müssen nichts weiter unternehmen.

**Uphold findings**
- `PERMIT`: Wir haben unsere Unterlagen geprüft und für dieses Fahrzeug keine Parkberechtigung gefunden, die am {charge_date} für {site} gültig war.
- `PAID`: Wir haben unsere Zahlungsdaten geprüft und für dieses Fahrzeug keine Zahlung für {site} gefunden, die den {charge_date} um {charge_time} Uhr abdeckt.
- `GRACE`: Unsere Kulanzzeit beträgt 10 Minuten nach Ende der bezahlten Parkzeit. Wir haben für dieses Fahrzeug keine Zahlung für {site} gefunden, die innerhalb der 10 Minuten vor der Kontrolle endete.

**Several-grounds intro**
> Sie haben mehrere Gründe genannt. Wir haben jeden davon geprüft:

**Uphold closing**
> Die Zahlungsaufforderung bleibt daher bestehen. Wenn Sie Nachweise haben, die uns noch nicht vorliegen, zum Beispiel eine Kopie Ihrer Parkberechtigung oder Ihre Zahlungsbestätigung, antworten Sie bitte innerhalb von 28 Tagen auf diese Nachricht. Wir prüfen Ihren Fall dann erneut.

**Sign-off**
> Mit freundlichen Grüßen
> Ihr Parkservice-Team

## Example: assembled drafts from the test set

**OBJ-002, cancel, German**
> Sehr geehrte Damen und Herren,
>
> vielen Dank für Ihren Einspruch gegen die Zahlungsaufforderung PCN-2026-10002 für das Fahrzeug M-KR 4821 auf dem Parkplatz Hospital Lane am 04.11.2026 um 15:10 Uhr.
>
> Wir haben unsere Unterlagen geprüft und für dieses Fahrzeug eine Parkberechtigung für Hospital Lane gefunden, gültig vom 01.07.2026 bis zum 30.06.2027.
>
> Wir haben die Zahlungsaufforderung daher storniert. Sie müssen nichts weiter unternehmen.
>
> Mit freundlichen Grüßen
> Ihr Parkservice-Team

**OBJ-032, uphold with several grounds, German**
> Sehr geehrte Damen und Herren,
>
> vielen Dank für Ihren Einspruch gegen die Zahlungsaufforderung PCN-2026-10032 für das Fahrzeug H-CB 7781 auf dem Parkplatz Retail Park West am 09.11.2026 um 17:40 Uhr.
>
> Sie haben mehrere Gründe genannt. Wir haben jeden davon geprüft:
> - Wir haben unsere Zahlungsdaten geprüft und für dieses Fahrzeug keine Zahlung für Retail Park West gefunden, die den 09.11.2026 um 17:40 Uhr abdeckt.
> - Unsere Kulanzzeit beträgt 10 Minuten nach Ende der bezahlten Parkzeit. Wir haben für dieses Fahrzeug keine Zahlung für Retail Park West gefunden, die innerhalb der 10 Minuten vor der Kontrolle endete.
>
> Die Zahlungsaufforderung bleibt daher bestehen. Wenn Sie Nachweise haben, die uns noch nicht vorliegen, zum Beispiel eine Kopie Ihrer Parkberechtigung oder Ihre Zahlungsbestätigung, antworten Sie bitte innerhalb von 28 Tagen auf diese Nachricht. Wir prüfen Ihren Fall dann erneut.
>
> Mit freundlichen Grüßen
> Ihr Parkservice-Team

**OBJ-018, cancel, English**
> Dear Sir or Madam,
>
> Thank you for your objection to parking charge PCN-2026-10018 for vehicle CE14 YHD at Retail Park West on 3 November 2026 at 15:06.
>
> Your paid parking ended at 15:00, 6 minutes before the charge was issued. This is within our grace period of 10 minutes.
>
> We have therefore cancelled the charge. You do not need to do anything further.
>
> Kind regards
> Parking Services Team
