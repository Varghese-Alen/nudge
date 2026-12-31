# Group ride plan

*Plan written 30 December 2026. Nothing here is built. Pictures: `design/group-ride.html`.*

**Goal:** up to 8 people who chose to ride together can see each other on the Nudge map. Phones share positions over mobile
internet. Nudge needs no new parts.

## What the rider does

1. **Start a group** in the phone app. The app makes a private link and a QR code.
2. **Friends open the link** or scan the code, and choose a tag of one or two characters (A, 7, A1, AR, 07). A tag already in use is refused.
3. **Everyone starts their own ride.** Routes and destinations may differ.
4. **Turn the dial to Map.** You are the double ring. Friends are circles filled with tiny dots, with their tag.
5. **Sharing stops** when you arrive, press Stop or leave. The group closes after 12 hours at the latest.

There is no short code to type. A short code is easy to guess, and the link also carries the key that keeps positions private.

## What the map shows

| Rider | On the map |
|---|---|
| Seen in the last 30 seconds | Tiny-dot circle with the tag |
| No news for 30 seconds to 5 minutes | Empty circle with the tag, at the last known place |
| No news for over 5 minutes | Taken off the map. The phone app shows when they were last seen |
| Outside the picture | Small arrow at the edge, with tag and distance |
| Two riders in the same spot | One circle, the nearest rider's tag, and "+1" |

The route, the next turn and the trip card always win. A rider's circle never covers them.

## How it works

`Phone GPS → locked message → relay → friends' phones → Bluetooth → Nudge`

- **Phone:** sends its position every 10 seconds while moving, and every 30 seconds while stopped.
- **Relay:** a very small online service. It passes messages between phones in one group and stores no positions.
- **Privacy:** positions are encrypted on the phone with the key in the link. The relay cannot read them. It can still see internet
  addresses, message times and group size. Anyone who has the link can join, so the app shows everyone in the group and
  can start a new link.
- **Nudge:** gets one new Bluetooth message with ready-made pixel positions. It never gets real locations.

### New Bluetooth message, type 8 (draft)

Sent straight after the map (type 3), with the same counter, so riders are only drawn on the map they belong to.

| Byte | Size | Meaning |
|---|---|---|
| 0-2 | 3 | Version, type 8, counter of the matching map |
| 3 | 1 | Number of other riders, 0 to 7 |
| 4 | 7 each | Tag (2), x (1), y (1), state (1: live, old, at the edge), distance in 10 m steps (2) |

The largest is 53 bytes, inside the 64-byte limit.

## Relay: choice and cost

| | Cloudflare Workers with Durable Objects | Firebase Realtime Database |
|---|---|---|
| Free limit | 100,000 requests a day | 100 phones connected at once, 10 GB of downloads a month |
| Fits a group? | Yes, one small object for each group | Yes, but it is a database, so positions are stored until deleted |
| Others can run their own | Yes, one small open source program | Yes, with their own Firebase project |

**Choice: Cloudflare.** Eight riders sending every 10 seconds make 2,880 messages an hour. Cloudflare says it counts 20 incoming
messages as 1 request for billing. If the free limit counts the same way, it covers about 690 group-hours a day. If every message counts in full, it
covers about 34. Check this in a real test. Past the free limit it stops working until the next day, so the app must say "Group offline"
and carry on with navigation.

Sources, read 30 December 2026: [Cloudflare pricing](https://developers.cloudflare.com/durable-objects/platform/pricing),
[Firebase pricing](https://firebase.google.com/pricing), [Firebase limits](https://firebase.google.com/docs/database/usage/limits).

## Build order

| Stage | What gets made | Done when |
|---|---|---|
| 1. On this computer | Relay, encryption, message type 8, map drawing, 8 pretend riders | The virtual test shows a moving group, including lost signal, leaving and the same tag twice. No account needed |
| 2. Android app | Start, join, tag, rider list, Stop sharing | Two Android phones see each other through a test relay |
| 3. iPhone app | The same | An iPhone and an Android phone see each other. Needs a Mac |
| 4. Real ride | 3 or more riders as passengers or walking | One hour with locked phones; battery of phone and Nudge measured; positions no older than 30 seconds with signal |
| 5. Sharing it | Privacy page, limits against misuse, own relay guide | The checks below are settled |

If the relay fails at any stage, turn directions must keep working as if there were no group.

## To settle before other people use it

- **Google's terms:** may other riders be drawn next to Google's route?
- **Privacy law:** India's main data protection duties, including parental consent for children, are reported to start in May 2027.
  Location of a person is personal data. Get advice. Until then, adults only.
- **Phone battery:** not measured. The phone already uses GPS for navigation; the extra is the mobile data.
- **Who runs the relay:** the owner of the public app needs the Cloudflare account and answers for it.

## Left out of the first version

Chat, voice, ride history, rider speed, groups larger than 8, and seeing riders without a mobile signal. A "someone has fallen behind"
alert is the best next step after that.
