# 🔊 BONK! Custom Sound Effects

Drop your own audio files in **this folder** (`assets/sounds/`) to replace the
synthesised fallback sounds.  The game auto-detects them at startup.

## Supported Formats
`.wav` (preferred) → `.mp3` → `.ogg`  (tried in this order for each slot)

## File Slots

| Filename | When played | Notes |
|---|---|---|
| `hit.wav` | Normal mole bonked | Short, punchy |
| `miss.wav` | Mole escapes | Descending "whomp" |
| `combo.wav` | Combo ≥ 3 | Upbeat arpeggio |
| `bonus.wav` | Golden mole hit | Sparkly / celebratory |
| `danger.wav` | Red danger mole hit (life lost) | Harsh / alarming |
| `level_up.wav` | Level advance | Fanfare |
| `game_over.wav` | End of game | Dramatic |
| `countdown.wav` | Each tick of final 10-second countdown | Short bip |
| `appear.wav` | Mole pops up | Quick pop |
| `background_music.wav` | Loops during gameplay | Should loop cleanly |

## Tips
- Keep `hit.wav` under **0.3 s** so it doesn't overlap with rapid hits.
- `background_music.wav` **loops automatically** — edit out any silence at the end.
- All files are optional; any missing slot falls back to the synthesised version.
- Volume is controlled per-call in code (`sound.play("hit", volume=0.8)`).
