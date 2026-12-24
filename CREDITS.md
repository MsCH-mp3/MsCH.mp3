# Credits: sounds, videos and pictures by other people

The files below were **not made for this project**. They belong to their authors, they are **not covered by the
project's GPL license**, and naming an author here does not mean that the author gave permission or supports the
project. If you reuse this project, check the terms yourself or replace these files.

**Are you an author?** Open an issue and your file will be removed, or the credit corrected.

## Sounds

| File | Taken from | Author | Terms |
| --- | --- | --- | --- |
| `assets/sfx_cassette_in.mp3` | "Vcr cassette insertion" (ID 2690), [BigSoundBank](https://bigsoundbank.com) | Joseph SARDIN | CC0 per the [site's license](https://bigsoundbank.com/licenses.html); credit appreciated |
| `assets/sfx_cassette_out.mp3`, `assets/sfx_cassette_peek.mp3` | "Cassette player cassette" (ID 0571), [BigSoundBank](https://bigsoundbank.com) | Joseph SARDIN | CC0 per the [site's license](https://bigsoundbank.com/licenses.html); credit appreciated |
| `assets/sfx_cassette_close.mp3`, `assets/sfx_tape_start.mp3` | ["Cassette Tape Sound Effect - Ultimate"](https://www.youtube.com/watch?v=GpIC6VX-nAg) | Sound Effect Reaction | no license for reuse found |
| `assets/sfx_vinyl_start.mp3` | ["Vintage Gramophone Start and Place Needle on Record Sound EFX"](https://www.youtube.com/watch?v=97pGIXctGXY) | Dr. Sound Effects (provided to YouTube by The Orchard Enterprises) | no license for reuse found |
| `assets/sfx_gram_land.mp3`, `assets/sfx_gram_place.mp3` | ["Starting up Record Player Sound Effect"](https://www.youtube.com/watch?v=FzMebjj62Tk) | Princess Toadstool | no license for reuse found |
| `assets/sfx_tv_smash.mp3` | ["Ground Crash Sound Effects"](https://www.youtube.com/watch?v=XsiCZCtYu_c) | Celestial SFX | no license for reuse found |

The sounds are short cuts from these recordings.

Additional sounds: Joseph SARDIN - BigSoundBank.com

## Preset videos

| File | Author | Terms |
| --- | --- | --- |
| `dlc_src/layout/preset1.mp4` | Ruinedx | no license for reuse found |
| `dlc_src/layout/preset2.mp4` | RomancePlanet | no license for reuse found |

## Frutiger Aero pictures

| File | Author | Terms |
| --- | --- | --- |
| `dlc_src/styles/aero-bg.jpg` (wallpaper: meadow, city, bubbles) | **unknown**: if you know who made it, please open an issue | unknown |
| `dlc_src/styles/aero-friends.png` (messenger "buddies" icon) | appears to be the MSN / Windows Live Messenger icon, Microsoft | no license for reuse found |
| `dlc_src/styles/aero-mouse.png` (glossy mouse) | [Skeuoss](https://skeuoss.net) (the name is on the picture) | no license for reuse found |

MSN, Windows and other product names belong to their owners.

## Frutiger Metro wallpapers

| File | Author | Terms |
| --- | --- | --- |
| `dlc_src/styles/metro-boombox.webp` ("Frutiger metro": boombox and record) | NezukoRempaDeviart07 (DeviantArt) | no license for reuse found |
| `dlc_src/styles/metro-rings.webp` ("Frutiger Metro wallpaper by me": rings and stars) | selene switchblade (Pinterest) | the author's note says "feel free to use" |

## Software

Not stored in this repository; installed by `pip`, downloaded when needed, or added by whoever builds the app.

| Part | License | Used for |
| --- | --- | --- |
| [Flask](https://github.com/pallets/flask) and its dependencies | BSD-3-Clause | the local server |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | search and stream addresses |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) | BSD-2-Clause | ships an FFmpeg program |
| [FFmpeg](https://ffmpeg.org) (the gyan.dev build inside imageio-ffmpeg) | GPL-3.0 | audio and video work |
| [NumPy](https://numpy.org) | BSD-3-Clause | sound analysis |
| [pywebview](https://github.com/r0x0r/pywebview) | BSD-3-Clause | the app window |
| [pythonnet](https://github.com/pythonnet/pythonnet) | MIT | used by pywebview on Windows |
| [PyInstaller](https://pyinstaller.org) | GPL-2.0 with an exception for built programs | building the .exe |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) (optional) | MIT | voice separation |
| UVR-MDX-NET-Voc_FT model, [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) (optional) | credit the UVR authors | voice separation |
| [cloudflared](https://github.com/cloudflare/cloudflared) (downloaded only on request) | Apache-2.0 | public Jam link |

If you give a built `.exe` to other people, it contains FFmpeg under the GPL: keep the source available.

## Beat Lab drum kits

One-shot sounds from [Freesound](https://freesound.org), all under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) (no rights reserved). Thanks to every author.

| File | Sound | Author |
| --- | --- | --- |
| `dlc_src/beatlab/kits/808-kick.mp3` | [KickAC.aif](https://freesound.org/people/bdu/sounds/808/) | bdu |
| `dlc_src/beatlab/kits/808-snare.mp3` | [FD808A Snare.wav](https://freesound.org/people/Uberproduktion/sounds/455642/) | Uberproduktion |
| `dlc_src/beatlab/kits/808-clap.mp3` | [Clap-13.wav](https://freesound.org/people/Sorinious_Genious/sounds/561113/) | Sorinious_Genious |
| `dlc_src/beatlab/kits/808-hat.mp3` | [CHihat.wav](https://freesound.org/people/esentpietellem/sounds/334070/) | esentpietellem |
| `dlc_src/beatlab/kits/808-open-hat.mp3` | [TR08_HhOpen01.WAV](https://freesound.org/people/Karman_Lyne/sounds/519307/) | Karman_Lyne |
| `dlc_src/beatlab/kits/808-cowbell.mp3` | [FD808A Cowbell.wav](https://freesound.org/people/Uberproduktion/sounds/455635/) | Uberproduktion |
| `dlc_src/beatlab/kits/808-rim.mp3` | [TR08_RimShot01.WAV](https://freesound.org/people/Karman_Lyne/sounds/520172/) | Karman_Lyne |
| `dlc_src/beatlab/kits/808-bass.mp3` | [808 jungle bass](https://freesound.org/people/bartsimp1/sounds/734852/) | bartsimp1 |
| `dlc_src/beatlab/kits/808-tom.mp3` | [TR08_LTom01.WAV](https://freesound.org/people/Karman_Lyne/sounds/520169/) | Karman_Lyne |
| `dlc_src/beatlab/kits/808-kick-2.mp3` | [808 Deep kick](https://freesound.org/people/EKVelika/sounds/208447/) | EKVelika |
| `dlc_src/beatlab/kits/808-kick-3.mp3` | [Cannon 808'd kick.wav](https://freesound.org/people/Remedial/sounds/135549/) | Remedial |
| `dlc_src/beatlab/kits/808-kick-4.mp3` | [Kick Sylenth1 C](https://freesound.org/people/EKVelika/sounds/188099/) | EKVelika |
| `dlc_src/beatlab/kits/808-kick-5.mp3` | [kick long tr-8](https://freesound.org/people/electronicmotion/sounds/367059/) | electronicmotion |
| `dlc_src/beatlab/kits/808-kick-6.mp3` | [wet kick](https://freesound.org/people/t-wigs/sounds/868518/) | t-wigs |
| `dlc_src/beatlab/kits/808-snare-2.mp3` | [NoiseySnare.wav](https://freesound.org/people/alexthegr81/sounds/244367/) | alexthegr81 |
| `dlc_src/beatlab/kits/808-snare-3.mp3` | [TapeSnare_22.wav](https://freesound.org/people/alexthegr81/sounds/212240/) | alexthegr81 |
| `dlc_src/beatlab/kits/808-snare-4.mp3` | [Dirty Snare.wav](https://freesound.org/people/alexthegr81/sounds/320870/) | alexthegr81 |
| `dlc_src/beatlab/kits/808-snare-5.mp3` | [Waldorf M - 808 style Snare _ D2](https://freesound.org/people/voxlab/sounds/646011/) | voxlab |
| `dlc_src/beatlab/kits/808-clap-2.mp3` | [Clap  (9).wav](https://freesound.org/people/Rippleys_Circus/sounds/542837/) | Rippleys_Circus |
| `dlc_src/beatlab/kits/808-clap-3.mp3` | [Diamond_Clap_05.wav](https://freesound.org/people/Stumber/sounds/199266/) | Stumber |
| `dlc_src/beatlab/kits/808-hat-2.mp3` | [TR08_HhClosed01.WAV](https://freesound.org/people/Karman_Lyne/sounds/519308/) | Karman_Lyne |
| `dlc_src/beatlab/kits/808-hat-3.mp3` | [FD808A HiHat closed.wav](https://freesound.org/people/Uberproduktion/sounds/455639/) | Uberproduktion |
| `dlc_src/beatlab/kits/808-hat-4.mp3` | [Classic_TR_909_HatClosed_JdXi_1](https://freesound.org/people/GRD-music-/sounds/414967/) | GRD-music- |
| `dlc_src/beatlab/kits/808-open-hat-2.mp3` | [hat that accidentally became a snar.wav](https://freesound.org/people/catawake/sounds/497237/) | catawake |
| `dlc_src/beatlab/kits/808-tom-2.mp3` | [TR08_MTom01.WAV](https://freesound.org/people/Karman_Lyne/sounds/520174/) | Karman_Lyne |
| `dlc_src/beatlab/kits/808-tom-3.mp3` | [808tom.WAV](https://freesound.org/people/stomachache/sounds/158658/) | stomachache |
| `dlc_src/beatlab/kits/808-bass-2.mp3` | [808 key A](https://freesound.org/people/1102bpm/sounds/732223/) | 1102bpm |
| `dlc_src/beatlab/kits/808-bass-3.mp3` | [burnout (808)_C3](https://freesound.org/people/grvmusic/sounds/717961/) | grvmusic |
| `dlc_src/beatlab/kits/808-bass-4.mp3` | [LCU_808_11_C#.wav](https://freesound.org/people/Loop_Cult/sounds/484647/) | Loop_Cult |
| `dlc_src/beatlab/kits/808-conga.mp3` | [TR08_MConga01.WAV](https://freesound.org/people/Karman_Lyne/sounds/520167/) | Karman_Lyne |
| `dlc_src/beatlab/kits/808-conga-2.mp3` | [FD808A Conga low.wav](https://freesound.org/people/Uberproduktion/sounds/455637/) | Uberproduktion |
| `dlc_src/beatlab/kits/808-clave.mp3` | [FD808A Claves.wav](https://freesound.org/people/Uberproduktion/sounds/455631/) | Uberproduktion |
| `dlc_src/beatlab/kits/909-kick.mp3` | [909 kICK.WAV](https://freesound.org/people/ZeSoundResearchInc./sounds/145775/) | ZeSoundResearchInc. |
| `dlc_src/beatlab/kits/909-snare.mp3` | [909 Sn 02a dry.wav](https://freesound.org/people/sakebeats/sounds/176352/) | sakebeats |
| `dlc_src/beatlab/kits/909-clap.mp3` | [CLAPSNARE.wav](https://freesound.org/people/alexthegr81/sounds/266878/) | alexthegr81 |
| `dlc_src/beatlab/kits/909-open-hat.mp3` | [Classic_TR_909_HatOpen_JdXi_5](https://freesound.org/people/GRD-music-/sounds/414971/) | GRD-music- |
| `dlc_src/beatlab/kits/909-crash.mp3` | [Normalized 909 Crash Cymbal](https://freesound.org/people/3nderium/sounds/743638/) | 3nderium |
| `dlc_src/beatlab/kits/909-ride.mp3` | [Long Ride Cymbal 2](https://freesound.org/people/Cringegaming64yt/sounds/567213/) | Cringegaming64yt |
| `dlc_src/beatlab/kits/909-hat.mp3` | [Mini 909ish Open Hat](https://freesound.org/people/Rodrigo The Mad/sounds/165028/) | Rodrigo The Mad |
| `dlc_src/beatlab/kits/909-kick-2.mp3` | [909Kickdist.wav](https://freesound.org/people/Blackie666/sounds/84729/) | Blackie666 |
| `dlc_src/beatlab/kits/909-kick-3.mp3` | [SuperKick-Trance 3](https://freesound.org/people/Trevor.Net/sounds/720538/) | Trevor.Net |
| `dlc_src/beatlab/kits/909-kick-4.mp3` | [909 Kick 4](https://freesound.org/people/CAT-FOX_ALEX/sounds/871043/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/909-kick-5.mp3` | [Hardcore\Gabber Kick](https://freesound.org/people/Hard3eat/sounds/178225/) | Hard3eat |
| `dlc_src/beatlab/kits/909-kick-6.mp3` | [bd_appetizer.wav](https://freesound.org/people/DWSD/sounds/183093/) | DWSD |
| `dlc_src/beatlab/kits/909-kick-7.mp3` | [Gabber Kick 12](https://freesound.org/people/CAT-FOX_ALEX/sounds/872457/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/909-snare-2.mp3` | [200hz Smack Snare.wav](https://freesound.org/people/alexthegr81/sounds/250290/) | alexthegr81 |
| `dlc_src/beatlab/kits/909-snare-3.mp3` | [Transient Snare_1.wav](https://freesound.org/people/alexthegr81/sounds/329903/) | alexthegr81 |
| `dlc_src/beatlab/kits/909-snare-4.mp3` | [Alexthegr81_Punchy Snare_Evolution_2.wav](https://freesound.org/people/alexthegr81/sounds/221083/) | alexthegr81 |
| `dlc_src/beatlab/kits/909-snare-5.mp3` | [Delicious Dubstep Snare.wav](https://freesound.org/people/alexthegr81/sounds/278978/) | alexthegr81 |
| `dlc_src/beatlab/kits/909-clap-2.mp3` | [Classic_TR_909_Clap_JdXi_5](https://freesound.org/people/GRD-music-/sounds/414951/) | GRD-music- |
| `dlc_src/beatlab/kits/909-ride-2.mp3` | [crisp ride.wav](https://freesound.org/people/DreStortion/sounds/493688/) | DreStortion |
| `dlc_src/beatlab/kits/909-crash-2.mp3` | [909 TR Crash Cymbal](https://freesound.org/people/extremonomia/sounds/719048/) | extremonomia |
| `dlc_src/beatlab/kits/trap-kick.mp3` | [Trap Kick 1](https://freesound.org/people/muffin3k/sounds/501553/) | muffin3k |
| `dlc_src/beatlab/kits/trap-snare.mp3` | [Trap Snare 1](https://freesound.org/people/muffin3k/sounds/493966/) | muffin3k |
| `dlc_src/beatlab/kits/trap-clap.mp3` | [Dance Clap](https://freesound.org/people/Teyloh/sounds/731545/) | Teyloh |
| `dlc_src/beatlab/kits/trap-hat.mp3` | [PUNK_hihat](https://freesound.org/people/loyalty_/sounds/852872/) | loyalty_ |
| `dlc_src/beatlab/kits/trap-open-hat.mp3` | [Dance Open Hat](https://freesound.org/people/Teyloh/sounds/731552/) | Teyloh |
| `dlc_src/beatlab/kits/trap-perc.mp3` | [Bark Clap](https://freesound.org/people/8bitmyketison/sounds/701340/) | 8bitmyketison |
| `dlc_src/beatlab/kits/trap-808.mp3` | [KALPC 808 [1lovewav]](https://freesound.org/people/1LOVE/sounds/635290/) | 1LOVE |
| `dlc_src/beatlab/kits/trap-kick-2.mp3` | [Dance Kick](https://freesound.org/people/Teyloh/sounds/731549/) | Teyloh |
| `dlc_src/beatlab/kits/trap-kick-3.mp3` | [Trap Kick 2](https://freesound.org/people/muffin3k/sounds/508909/) | muffin3k |
| `dlc_src/beatlab/kits/trap-kick-4.mp3` | [BD Magneto.wav](https://freesound.org/people/8bitmyketison/sounds/699695/) | 8bitmyketison |
| `dlc_src/beatlab/kits/trap-kick-5.mp3` | [Kick (4).wav](https://freesound.org/people/Rippleys_Circus/sounds/542899/) | Rippleys_Circus |
| `dlc_src/beatlab/kits/trap-kick-6.mp3` | [fan kick](https://freesound.org/people/harrisonlace/sounds/745491/) | harrisonlace |
| `dlc_src/beatlab/kits/trap-snare-2.mp3` | [Trap Snare 2](https://freesound.org/people/muffin3k/sounds/517297/) | muffin3k |
| `dlc_src/beatlab/kits/trap-snare-3.mp3` | [Dance Snare](https://freesound.org/people/Teyloh/sounds/731559/) | Teyloh |
| `dlc_src/beatlab/kits/trap-snare-4.mp3` | [Foley Snare_001](https://freesound.org/people/schattentanz_studio/sounds/536309/) | schattentanz_studio |
| `dlc_src/beatlab/kits/trap-snare-5.mp3` | [DR Snare 053](https://freesound.org/people/deadrobotmusic/sounds/577240/) | deadrobotmusic |
| `dlc_src/beatlab/kits/trap-clap-2.mp3` | [fan clap](https://freesound.org/people/harrisonlace/sounds/745488/) | harrisonlace |
| `dlc_src/beatlab/kits/trap-clap-3.mp3` | [Clap Snare](https://freesound.org/people/eryps/sounds/355065/) | eryps |
| `dlc_src/beatlab/kits/trap-clap-4.mp3` | [clap_caviar.wav](https://freesound.org/people/harrisonlace/sounds/647745/) | harrisonlace |
| `dlc_src/beatlab/kits/trap-hat-2.mp3` | [Openhihat (8).wav](https://freesound.org/people/Rippleys_Circus/sounds/542908/) | Rippleys_Circus |
| `dlc_src/beatlab/kits/trap-808-2.mp3` | [Sorrow State zay 808.wav](https://freesound.org/people/tkky/sounds/514880/) | tkky |
| `dlc_src/beatlab/kits/trap-808-3.mp3` | [808_dalmation_C.wav](https://freesound.org/people/harrisonlace/sounds/646403/) | harrisonlace |
| `dlc_src/beatlab/kits/trap-808-4.mp3` | [808 short growl C](https://freesound.org/people/mm11x9/sounds/827871/) | mm11x9 |
| `dlc_src/beatlab/kits/trap-snap.mp3` | [finger-snap.ogg](https://freesound.org/people/pbimal/sounds/646704/) | pbimal |
| `dlc_src/beatlab/kits/trap-snap-2.mp3` | [SFX_SIMPLESNAPS_triples_04.wav](https://freesound.org/people/MrFossy/sounds/589143/) | MrFossy |
| `dlc_src/beatlab/kits/phonk-cowbell.mp3` | [Cowbell.wav](https://freesound.org/people/HUMANOISEMAKER/sounds/148931/) | HUMANOISEMAKER |
| `dlc_src/beatlab/kits/phonk-kick.mp3` | [BrazilianFunk Kick-BIG KICK 2](https://freesound.org/people/CAT-FOX_ALEX/sounds/860394/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/phonk-snare.mp3` | [Phonk Stomping Snare](https://freesound.org/people/CAT-FOX_ALEX/sounds/829814/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/phonk-hat.mp3` | [LoFi KO HiHat closed.wav](https://freesound.org/people/Uberproduktion/sounds/563669/) | Uberproduktion |
| `dlc_src/beatlab/kits/phonk-808.mp3` | [Headz 808.wav](https://freesound.org/people/El_Bardo/sounds/521145/) | El_Bardo |
| `dlc_src/beatlab/kits/phonk-vox.mp3` | [BrazilianFunk FX Volcal One-Shot 2-Zomebie Moan](https://freesound.org/people/CAT-FOX_ALEX/sounds/851207/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/phonk-cowbell-2.mp3` | [Cowbell2.wav](https://freesound.org/people/Neotone/sounds/75339/) | Neotone |
| `dlc_src/beatlab/kits/phonk-cowbell-3.mp3` | [COWBELL WITH BLASTICK](https://freesound.org/people/curesforbrokenhearts/sounds/432202/) | curesforbrokenhearts |
| `dlc_src/beatlab/kits/phonk-cowbell-4.mp3` | [pbr_can 13 cowbell.wav](https://freesound.org/people/Ayavaron/sounds/126482/) | Ayavaron |
| `dlc_src/beatlab/kits/phonk-cowbell-5.mp3` | [Percussion - G3 (Cowbell1_Hit_v4_rr1_Sum.wav)](https://freesound.org/people/sgossner/sounds/373420/) | sgossner |
| `dlc_src/beatlab/kits/phonk-kick-2.mp3` | [kick_uppercut.wav](https://freesound.org/people/harrisonlace/sounds/704245/) | harrisonlace |
| `dlc_src/beatlab/kits/phonk-kick-3.mp3` | [BrazilianFunk Subbsive Kick 2](https://freesound.org/people/CAT-FOX_ALEX/sounds/851668/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/phonk-kick-4.mp3` | [Rnb Kick 5](https://freesound.org/people/CAT-FOX_ALEX/sounds/866443/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/phonk-kick-5.mp3` | [BrazilianFunk Kick Design Tool-Stretch Material 2](https://freesound.org/people/CAT-FOX_ALEX/sounds/852324/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/phonk-snare-2.mp3` | [Lil Lofi Snare 9](https://freesound.org/people/deadrobotmusic/sounds/737300/) | deadrobotmusic |
| `dlc_src/beatlab/kits/phonk-snare-3.mp3` | [lo-fi snare 4.wav](https://freesound.org/people/reathance/sounds/503793/) | reathance |
| `dlc_src/beatlab/kits/phonk-snare-4.mp3` | [lo-fi snare 2.wav](https://freesound.org/people/reathance/sounds/503789/) | reathance |
| `dlc_src/beatlab/kits/phonk-hat-2.mp3` | [lo-fi hi hat.wav](https://freesound.org/people/reathance/sounds/503778/) | reathance |
| `dlc_src/beatlab/kits/phonk-hat-3.mp3` | [Hi-Hat Closed 8.mp3](https://freesound.org/people/blakengouda/sounds/509972/) | blakengouda |
| `dlc_src/beatlab/kits/phonk-hat-4.mp3` | [closedhatROOMPhrase 010.wav](https://freesound.org/people/stomachache/sounds/140536/) | stomachache |
| `dlc_src/beatlab/kits/phonk-open-hat.mp3` | [Open Hihat 002](https://freesound.org/people/Mo-reno-lopez/sounds/668896/) | Mo-reno-lopez |
| `dlc_src/beatlab/kits/phonk-open-hat-2.mp3` | [HIHAT_acccent1jazzy1.wav](https://freesound.org/people/jannevse/sounds/614391/) | jannevse |
| `dlc_src/beatlab/kits/phonk-808-2.mp3` | [Distorted 808.wav](https://freesound.org/people/dantheman5491/sounds/47928/) | dantheman5491 |
| `dlc_src/beatlab/kits/phonk-808-3.mp3` | [garbage808](https://freesound.org/people/SelectDetail57/sounds/750354/) | SelectDetail57 |
| `dlc_src/beatlab/kits/phonk-808-4.mp3` | [808 Kick B.wav](https://freesound.org/people/0AI/sounds/554649/) | 0AI |
| `dlc_src/beatlab/kits/phonk-vox-2.mp3` | [vox_kick_dirty.wav](https://freesound.org/people/speakwithanimals/sounds/538655/) | speakwithanimals |
| `dlc_src/beatlab/kits/phonk-vox-3.mp3` | [Vocal letter "a"](https://freesound.org/people/DarkTemps/sounds/416338/) | DarkTemps |
| `dlc_src/beatlab/kits/phonk-vox-4.mp3` | [Chopped S perc](https://freesound.org/people/Sadiquecat/sounds/800416/) | Sadiquecat |
| `dlc_src/beatlab/kits/phonk-clap.mp3` | [Clap lofi.wav](https://freesound.org/people/Sami_Kullström/sounds/523175/) | Sami_Kullström |
| `dlc_src/beatlab/kits/phonk-clap-2.mp3` | [Chirp Clap](https://freesound.org/people/KulaY/sounds/871350/) | KulaY |
| `dlc_src/beatlab/kits/boom-bap-kick.mp3` | [Boom Bap Kick 1](https://freesound.org/people/tripjazz/sounds/509597/) | tripjazz |
| `dlc_src/beatlab/kits/boom-bap-snare.mp3` | [Boom Bap Snare](https://freesound.org/people/CrushedLoops/sounds/676253/) | CrushedLoops |
| `dlc_src/beatlab/kits/boom-bap-hat.mp3` | [Hip Hop Closed Hihat](https://freesound.org/people/ToxicFilmzSRsounds/sounds/448223/) | ToxicFilmzSRsounds |
| `dlc_src/beatlab/kits/boom-bap-open-hat.mp3` | [Free Art Group Open Hat - Nova Sound](https://freesound.org/people/NovaSoundTechnology/sounds/727106/) | NovaSoundTechnology |
| `dlc_src/beatlab/kits/boom-bap-rim.mp3` | [Snare (snare3_rimshot_ff_1.wav)](https://freesound.org/people/sgossner/sounds/375451/) | sgossner |
| `dlc_src/beatlab/kits/boom-bap-shaker.mp3` | [ShakerSal(07).wav](https://freesound.org/people/fernandolins86/sounds/448155/) | fernandolins86 |
| `dlc_src/beatlab/kits/boom-bap-scratch.mp3` | [Vinyl Scratch](https://freesound.org/people/ChuckChuckGoof/sounds/668909/) | ChuckChuckGoof |
| `dlc_src/beatlab/kits/boom-bap-kick-2.mp3` | [Hip Hop Kick](https://freesound.org/people/ToxicFilmzSRsounds/sounds/448222/) | ToxicFilmzSRsounds |
| `dlc_src/beatlab/kits/boom-bap-kick-3.mp3` | [kick_think.wav](https://freesound.org/people/harrisonlace/sounds/611641/) | harrisonlace |
| `dlc_src/beatlab/kits/boom-bap-kick-4.mp3` | [99 Break Kick Drum - Nova Sound](https://freesound.org/people/NovaSoundTechnology/sounds/347109/) | NovaSoundTechnology |
| `dlc_src/beatlab/kits/boom-bap-kick-5.mp3` | [HH Bassdrum](https://freesound.org/people/Hard3eat/sounds/272500/) | Hard3eat |
| `dlc_src/beatlab/kits/boom-bap-snare-2.mp3` | [Dub/Dnb/Glitch-Hop Koan Style Snare](https://freesound.org/people/Hybrid_V/sounds/319612/) | Hybrid_V |
| `dlc_src/beatlab/kits/boom-bap-snare-3.mp3` | [BreaksBack Hip Hop Snare Drum - Nova Sound](https://freesound.org/people/NovaSoundTechnology/sounds/347110/) | NovaSoundTechnology |
| `dlc_src/beatlab/kits/boom-bap-snare-4.mp3` | [Eracist Hip Hop Snare Drum - Nova Sound](https://freesound.org/people/NovaSoundTechnology/sounds/347113/) | NovaSoundTechnology |
| `dlc_src/beatlab/kits/boom-bap-snare-5.mp3` | [Oberheim DMX snare](https://freesound.org/people/T_roy_920/sounds/338705/) | T_roy_920 |
| `dlc_src/beatlab/kits/boom-bap-hat-2.mp3` | [Bread HiHat - Nova Sound](https://freesound.org/people/NovaSoundTechnology/sounds/727101/) | NovaSoundTechnology |
| `dlc_src/beatlab/kits/boom-bap-rim-2.mp3` | [Rimshot](https://freesound.org/people/snafic/sounds/732557/) | snafic |
| `dlc_src/beatlab/kits/boom-bap-rim-3.mp3` | [rimshot.wav](https://freesound.org/people/bitsmart/sounds/26245/) | bitsmart |
| `dlc_src/beatlab/kits/boom-bap-shaker-2.mp3` | [shaker.wav](https://freesound.org/people/ondrosik/sounds/183165/) | ondrosik |
| `dlc_src/beatlab/kits/boom-bap-scratch-2.mp3` | [Vinyl Scratch.wav](https://freesound.org/people/Espinho123/sounds/647583/) | Espinho123 |
| `dlc_src/beatlab/kits/boom-bap-scratch-3.mp3` | [scratch5.wav](https://freesound.org/people/ondrosik/sounds/183164/) | ondrosik |
| `dlc_src/beatlab/kits/boom-bap-scratch-4.mp3` | [record_scratch.wav](https://freesound.org/people/ludvique/sounds/71853/) | ludvique |
| `dlc_src/beatlab/kits/boom-bap-scratch-5.mp3` | [DJ Scratch 1.wav](https://freesound.org/people/Trapmusicallstar/sounds/527374/) | Trapmusicallstar |
| `dlc_src/beatlab/kits/boom-bap-clap.mp3` | [Hip Hop Clap](https://freesound.org/people/ToxicFilmzSRsounds/sounds/448221/) | ToxicFilmzSRsounds |
| `dlc_src/beatlab/kits/boom-bap-clap-2.mp3` | [EraceTheHate Vox Hip Hop Hand Clap - Nova Sound](https://freesound.org/people/NovaSoundTechnology/sounds/347114/) | NovaSoundTechnology |
| `dlc_src/beatlab/kits/lo-fi-kick.mp3` | [Kick lofi.wav](https://freesound.org/people/Sami_Kullström/sounds/523172/) | Sami_Kullström |
| `dlc_src/beatlab/kits/lo-fi-snare.mp3` | [Snare lofi.wav](https://freesound.org/people/Sami_Kullström/sounds/523171/) | Sami_Kullström |
| `dlc_src/beatlab/kits/lo-fi-hat.mp3` | [lo fi hat noise.wav](https://freesound.org/people/johnnypanic/sounds/647622/) | johnnypanic |
| `dlc_src/beatlab/kits/lo-fi-rim.mp3` | [Playtime Rim](https://freesound.org/people/adh.dreaming/sounds/662274/) | adh.dreaming |
| `dlc_src/beatlab/kits/lo-fi-vinyl.mp3` | [20080701 Kijjaz - Vinyl Start 01](https://freesound.org/people/kijjaz/sounds/525082/) | kijjaz |
| `dlc_src/beatlab/kits/lo-fi-kick-2.mp3` | [lo-fi kick 1.wav](https://freesound.org/people/reathance/sounds/503777/) | reathance |
| `dlc_src/beatlab/kits/lo-fi-kick-3.mp3` | [lo-fi kick 2.wav](https://freesound.org/people/reathance/sounds/503776/) | reathance |
| `dlc_src/beatlab/kits/lo-fi-kick-4.mp3` | [fat lo-fi kick.wav](https://freesound.org/people/reathance/sounds/503795/) | reathance |
| `dlc_src/beatlab/kits/lo-fi-kick-5.mp3` | [lo-fi kick 3.wav](https://freesound.org/people/reathance/sounds/503775/) | reathance |
| `dlc_src/beatlab/kits/lo-fi-kick-6.mp3` | [Lo fi kick drum 00.wav](https://freesound.org/people/johnnypanic/sounds/647618/) | johnnypanic |
| `dlc_src/beatlab/kits/lo-fi-snare-2.mp3` | [lo-fi snare 3.wav](https://freesound.org/people/reathance/sounds/503794/) | reathance |
| `dlc_src/beatlab/kits/lo-fi-snare-3.mp3` | [lo-fi snare 1.wav](https://freesound.org/people/reathance/sounds/503790/) | reathance |
| `dlc_src/beatlab/kits/lo-fi-snare-4.mp3` | [lo fi snare 01.wav](https://freesound.org/people/johnnypanic/sounds/647620/) | johnnypanic |
| `dlc_src/beatlab/kits/lo-fi-snare-5.mp3` | [[Drums] white-noise-type snare](https://freesound.org/people/waveplaySFX/sounds/250555/) | waveplaySFX |
| `dlc_src/beatlab/kits/lo-fi-snare-6.mp3` | [glitch snare](https://freesound.org/people/OneFunnyLittleMan8/sounds/868139/) | OneFunnyLittleMan8 |
| `dlc_src/beatlab/kits/lo-fi-hat-2.mp3` | [magoth hat.wav](https://freesound.org/people/DreStortion/sounds/509518/) | DreStortion |
| `dlc_src/beatlab/kits/lo-fi-hat-3.mp3` | [8-bit Soft Hi-Hat](https://freesound.org/people/JapanYoshiTheGamer/sounds/361267/) | JapanYoshiTheGamer |
| `dlc_src/beatlab/kits/lo-fi-hat-4.mp3` | [tom-lo-with-click-hat.wav](https://freesound.org/people/burnttoys/sounds/9528/) | burnttoys |
| `dlc_src/beatlab/kits/lo-fi-hat-5.mp3` | [Cl Hat.wav](https://freesound.org/people/KaiRo_kiel/sounds/555559/) | KaiRo_kiel |
| `dlc_src/beatlab/kits/lo-fi-rim-2.mp3` | [DW Rimclick - 003 (Edit).wav](https://freesound.org/people/DanVGC++/sounds/689477/) | DanVGC++ |
| `dlc_src/beatlab/kits/lo-fi-rim-3.mp3` | [9 Panasonic Side Stick 1.aif](https://freesound.org/people/darcyadam/sounds/634274/) | darcyadam |
| `dlc_src/beatlab/kits/lo-fi-vinyl-2.mp3` | [Vinyl Dust](https://freesound.org/people/mitchanary/sounds/505173/) | mitchanary |
| `dlc_src/beatlab/kits/lo-fi-vinyl-3.mp3` | [vinyl skipping.wav](https://freesound.org/people/Jackie-makes-noiz/sounds/544176/) | Jackie-makes-noiz |
| `dlc_src/beatlab/kits/lo-fi-snap.mp3` | [Clear Finger Snap](https://freesound.org/people/Unicornaphobist/sounds/272174/) | Unicornaphobist |
| `dlc_src/beatlab/kits/lo-fi-snap-2.mp3` | [Finger Snap](https://freesound.org/people/G.M_Isaac/sounds/860147/) | G.M_Isaac |
| `dlc_src/beatlab/kits/lo-fi-clap.mp3` | [Belt Click Clap](https://freesound.org/people/casperhazebeats/sounds/827583/) | casperhazebeats |
| `dlc_src/beatlab/kits/lo-fi-clap-2.mp3` | [8-bit Soft Clap or Snare](https://freesound.org/people/JapanYoshiTheGamer/sounds/361262/) | JapanYoshiTheGamer |
| `dlc_src/beatlab/kits/house-kick.mp3` | [BIG ROOM KICK [PUNCHY].wav](https://freesound.org/people/xKPL_Klawz/sounds/265328/) | xKPL_Klawz |
| `dlc_src/beatlab/kits/house-clap.mp3` | [House Clap 1.wav](https://freesound.org/people/Akssu/sounds/465803/) | Akssu |
| `dlc_src/beatlab/kits/house-hat.mp3` | [Custom Champ Chant HiHat - Nova Sound](https://freesound.org/people/NovaSoundTechnology/sounds/198052/) | NovaSoundTechnology |
| `dlc_src/beatlab/kits/house-open-hat.mp3` | [Mini Open Hihat](https://freesound.org/people/Rodrigo The Mad/sounds/165027/) | Rodrigo The Mad |
| `dlc_src/beatlab/kits/house-shaker.mp3` | [[Drums] Noisy Hat Percussion](https://freesound.org/people/waveplaySFX/sounds/381826/) | waveplaySFX |
| `dlc_src/beatlab/kits/house-kick-2.mp3` | [kick_gettinglaid.wav](https://freesound.org/people/DWSD/sounds/171104/) | DWSD |
| `dlc_src/beatlab/kits/house-kick-3.mp3` | [Indonesian great kick 1.wav](https://freesound.org/people/Logicogonist/sounds/671086/) | Logicogonist |
| `dlc_src/beatlab/kits/house-kick-4.mp3` | [Kick - Heavy Electro.wav](https://freesound.org/people/TechGeekMusic/sounds/353397/) | TechGeekMusic |
| `dlc_src/beatlab/kits/house-kick-5.mp3` | [House/trance kick](https://freesound.org/people/Rodrigo The Mad/sounds/137722/) | Rodrigo The Mad |
| `dlc_src/beatlab/kits/house-kick-6.mp3` | [KICK 078](https://freesound.org/people/GioMilko/sounds/353759/) | GioMilko |
| `dlc_src/beatlab/kits/house-kick-7.mp3` | [[Kick] Standard Tech Kick](https://freesound.org/people/waveplaySFX/sounds/515519/) | waveplaySFX |
| `dlc_src/beatlab/kits/house-clap-2.mp3` | [clap 3.wav](https://freesound.org/people/nahmandub/sounds/131333/) | nahmandub |
| `dlc_src/beatlab/kits/house-hat-2.mp3` | [[Drums]  hi hat](https://freesound.org/people/waveplaySFX/sounds/250530/) | waveplaySFX |
| `dlc_src/beatlab/kits/house-open-hat-2.mp3` | [21 Open Hat Noise.aif](https://freesound.org/people/darcyadam/sounds/634264/) | darcyadam |
| `dlc_src/beatlab/kits/house-open-hat-3.mp3` | [jd open hat.wav](https://freesound.org/people/zinzan_101/sounds/91683/) | zinzan_101 |
| `dlc_src/beatlab/kits/house-open-hat-4.mp3` | [rd-6 o hihat.wav](https://freesound.org/people/laffik/sounds/638087/) | laffik |
| `dlc_src/beatlab/kits/house-shaker-2.mp3` | [Shakey Raves Drum.wav](https://freesound.org/people/Teaganbear/sounds/672600/) | Teaganbear |
| `dlc_src/beatlab/kits/house-shaker-3.mp3` | [22 Dirty Shaker.aif](https://freesound.org/people/darcyadam/sounds/634271/) | darcyadam |
| `dlc_src/beatlab/kits/house-snare.mp3` | [Snare](https://freesound.org/people/FlavioConcini/sounds/817489/) | FlavioConcini |
| `dlc_src/beatlab/kits/house-snare-2.mp3` | [Electronic Snare Drum 4](https://freesound.org/people/IanStarGem/sounds/275224/) | IanStarGem |
| `dlc_src/beatlab/kits/house-snare-3.mp3` | [Electronic Snare Drum #3](https://freesound.org/people/IanStarGem/sounds/271077/) | IanStarGem |
| `dlc_src/beatlab/kits/house-perc.mp3` | [[Perc] another perc](https://freesound.org/people/waveplaySFX/sounds/222060/) | waveplaySFX |
| `dlc_src/beatlab/kits/house-perc-2.mp3` | [AI_Perc Terror 7.wav](https://freesound.org/people/AlexIero_1/sounds/387187/) | AlexIero_1 |
| `dlc_src/beatlab/kits/techno-kick.mp3` | [kick_techno_blown_90s.wav](https://freesound.org/people/milkywaysurrounds_me/sounds/685927/) | milkywaysurrounds_me |
| `dlc_src/beatlab/kits/techno-clap.mp3` | [Clap 1](https://freesound.org/people/CAT-FOX_ALEX/sounds/858841/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/techno-hat.mp3` | [hihat_3.aif](https://freesound.org/people/asdftekno/sounds/20314/) | asdftekno |
| `dlc_src/beatlab/kits/techno-open-hat.mp3` | [HI-HAT_open_PO-12.aif](https://freesound.org/people/jannevse/sounds/669732/) | jannevse |
| `dlc_src/beatlab/kits/techno-rumble.mp3` | [kicks bass impacts subs by CVLTIV8R 99.wav](https://freesound.org/people/CVLTIV8R/sounds/794196/) | CVLTIV8R |
| `dlc_src/beatlab/kits/techno-perc.mp3` | [[Perc] metallic robot perc](https://freesound.org/people/waveplaySFX/sounds/222062/) | waveplaySFX |
| `dlc_src/beatlab/kits/techno-kick-2.mp3` | [RaeClickKick.wav](https://freesound.org/people/kendallbear/sounds/519639/) | kendallbear |
| `dlc_src/beatlab/kits/techno-kick-3.mp3` | [kick.wav](https://freesound.org/people/wouter.hisschemoller/sounds/101267/) | wouter.hisschemoller |
| `dlc_src/beatlab/kits/techno-kick-4.mp3` | [Hard Drum Kick - Destroyer](https://freesound.org/people/angelkunev/sounds/536545/) | angelkunev |
| `dlc_src/beatlab/kits/techno-kick-5.mp3` | [3xOsc Kick](https://freesound.org/people/Hard3eat/sounds/272461/) | Hard3eat |
| `dlc_src/beatlab/kits/techno-kick-6.mp3` | [Kick Techno Distorcionado.wav](https://freesound.org/people/Isaidlatente/sounds/488538/) | Isaidlatente |
| `dlc_src/beatlab/kits/techno-kick-7.mp3` | [Techno-Hardtechno Kick 3](https://freesound.org/people/CAT-FOX_ALEX/sounds/864447/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/techno-clap-2.mp3` | [[Drums] Techno clap/snare](https://freesound.org/people/waveplaySFX/sounds/417401/) | waveplaySFX |
| `dlc_src/beatlab/kits/techno-clap-3.mp3` | [Clap sound](https://freesound.org/people/karolist/sounds/370341/) | karolist |
| `dlc_src/beatlab/kits/techno-clap-4.mp3` | [CLAP_PO-12.aif](https://freesound.org/people/jannevse/sounds/669736/) | jannevse |
| `dlc_src/beatlab/kits/techno-hat-2.mp3` | [hihat_1.aif](https://freesound.org/people/asdftekno/sounds/20312/) | asdftekno |
| `dlc_src/beatlab/kits/techno-rumble-2.mp3` | [BrazilianFunk Rumble Kick 1-Processed](https://freesound.org/people/CAT-FOX_ALEX/sounds/851678/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/techno-rumble-3.mp3` | [kick18](https://freesound.org/people/r7verrun/sounds/873467/) | r7verrun |
| `dlc_src/beatlab/kits/techno-perc-2.mp3` | [SYT-Synthetic Perc 1](https://freesound.org/people/CAT-FOX_ALEX/sounds/850157/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/techno-perc-3.mp3` | [Metallic Perc Clap 02](https://freesound.org/people/8bitmyketison/sounds/701297/) | 8bitmyketison |
| `dlc_src/beatlab/kits/techno-perc-4.mp3` | [Metallic Percussion - A#/Bb](https://freesound.org/people/8bitmyketison/sounds/701112/) | 8bitmyketison |
| `dlc_src/beatlab/kits/techno-perc-5.mp3` | [Metallic hit](https://freesound.org/people/_jack/sounds/240213/) | _jack |
| `dlc_src/beatlab/kits/techno-snare.mp3` | [dissnares2.wav](https://freesound.org/people/puke34/sounds/56390/) | puke34 |
| `dlc_src/beatlab/kits/techno-snare-2.mp3` | [Chiptune Snare 2](https://freesound.org/people/IanStarGem/sounds/341816/) | IanStarGem |
| `dlc_src/beatlab/kits/techno-ride.mp3` | [571 ride a1.wav](https://freesound.org/people/HollandFord143/sounds/514730/) | HollandFord143 |
| `dlc_src/beatlab/kits/drill-hat.mp3` | [Hihat 10.wav](https://freesound.org/people/Rippleys_Circus/sounds/542804/) | Rippleys_Circus |
| `dlc_src/beatlab/kits/drill-808.mp3` | [Drill 808 bass (JH).wav](https://freesound.org/people/Johnnie_Holiday/sounds/679775/) | Johnnie_Holiday |
| `dlc_src/beatlab/kits/drill-kick.mp3` | [hard kick](https://freesound.org/people/shpira/sounds/323598/) | shpira |
| `dlc_src/beatlab/kits/drill-snare.mp3` | [tearout_snare_hard.wav](https://freesound.org/people/bl31gt0/sounds/559238/) | bl31gt0 |
| `dlc_src/beatlab/kits/drill-perc.mp3` | [Synth1 Rim-01.wav](https://freesound.org/people/csmag/sounds/203615/) | csmag |
| `dlc_src/beatlab/kits/drill-kick-2.mp3` | [Hard House Kick](https://freesound.org/people/chaosZMemes/sounds/488256/) | chaosZMemes |
| `dlc_src/beatlab/kits/drill-kick-3.mp3` | [Hard_Subby_Kick.mp3](https://freesound.org/people/NoirPantalon/sounds/102130/) | NoirPantalon |
| `dlc_src/beatlab/kits/drill-kick-4.mp3` | [Kick_01.wav](https://freesound.org/people/SirBedlam/sounds/161760/) | SirBedlam |
| `dlc_src/beatlab/kits/drill-kick-5.mp3` | [T Kick 2.wav](https://freesound.org/people/jarryd19/sounds/47696/) | jarryd19 |
| `dlc_src/beatlab/kits/drill-kick-6.mp3` | [Uptempo kick by Segucore](https://freesound.org/people/segucore/sounds/774948/) | segucore |
| `dlc_src/beatlab/kits/drill-snare-2.mp3` | [Alexthegr81_PunchySnare_Evolution_1.wav](https://freesound.org/people/alexthegr81/sounds/221082/) | alexthegr81 |
| `dlc_src/beatlab/kits/drill-snare-3.mp3` | [willow snare](https://freesound.org/people/shyl34n/sounds/866673/) | shyl34n |
| `dlc_src/beatlab/kits/drill-snare-4.mp3` | [Snare One!.wav](https://freesound.org/people/Einparkinger/sounds/337839/) | Einparkinger |
| `dlc_src/beatlab/kits/drill-snare-5.mp3` | [A random snare](https://freesound.org/people/boiyoudoge/sounds/568305/) | boiyoudoge |
| `dlc_src/beatlab/kits/drill-snare-6.mp3` | [distsnare.aif](https://freesound.org/people/asdftekno/sounds/20310/) | asdftekno |
| `dlc_src/beatlab/kits/drill-hat-2.mp3` | [Hi-Hat Closed Hit - Clean](https://freesound.org/people/TheEndOfACycle/sounds/674296/) | TheEndOfACycle |
| `dlc_src/beatlab/kits/drill-hat-3.mp3` | [Hihat_dry](https://freesound.org/people/heideldrum/sounds/846110/) | heideldrum |
| `dlc_src/beatlab/kits/drill-hat-4.mp3` | [Closed Hi Hat](https://freesound.org/people/M0nsterHD/sounds/811628/) | M0nsterHD |
| `dlc_src/beatlab/kits/drill-hat-5.mp3` | [rd-6 c hihat.wav](https://freesound.org/people/laffik/sounds/638084/) | laffik |
| `dlc_src/beatlab/kits/drill-perc-2.mp3` | [CR5000-rimshot_01](https://freesound.org/people/oceansonmars/sounds/820031/) | oceansonmars |
| `dlc_src/beatlab/kits/drill-perc-3.mp3` | [rim.wav](https://freesound.org/people/Godowan/sounds/240477/) | Godowan |
| `dlc_src/beatlab/kits/drill-perc-4.mp3` | [Welson-Rim__01](https://freesound.org/people/oceansonmars/sounds/823191/) | oceansonmars |
| `dlc_src/beatlab/kits/drill-808-2.mp3` | [JH 808 5 (C 2 sec).wav](https://freesound.org/people/Johnnie_Holiday/sounds/687927/) | Johnnie_Holiday |
| `dlc_src/beatlab/kits/drill-808-3.mp3` | [LCU_808_91_A#.wav](https://freesound.org/people/Loop_Cult/sounds/484635/) | Loop_Cult |
| `dlc_src/beatlab/kits/drill-clap.mp3` | [HandClap14.wav](https://freesound.org/people/bastianpusch/sounds/493717/) | bastianpusch |
| `dlc_src/beatlab/kits/drill-clap-2.mp3` | [Clap-9.wav](https://freesound.org/people/Sorinious_Genious/sounds/561119/) | Sorinious_Genious |
| `dlc_src/beatlab/kits/drill-open-hat.mp3` | [Mouth Hi-Hat with Zoom H4N](https://freesound.org/people/Soparnik/sounds/763444/) | Soparnik |
| `dlc_src/beatlab/kits/drill-open-hat-2.mp3` | [hat open3.wav](https://freesound.org/people/shpira/sounds/317097/) | shpira |
| `dlc_src/beatlab/kits/acoustic-snare.mp3` | [AD Snare.wav](https://freesound.org/people/Sound_Bar_KK/sounds/685867/) | Sound_Bar_KK |
| `dlc_src/beatlab/kits/acoustic-hat.mp3` | [Closed hi-hat sample](https://freesound.org/people/laserlife/sounds/401733/) | laserlife |
| `dlc_src/beatlab/kits/acoustic-open-hat.mp3` | [Fractanimal_Acoustic_Drum_Kit_High_Hat_Open_Close_2.wav](https://freesound.org/people/johnnydekk/sounds/581475/) | johnnydekk |
| `dlc_src/beatlab/kits/acoustic-ride.mp3` | [Fractanimal_Acoustic_Drum_Kit_Cymbal_Ride_Crash.wav](https://freesound.org/people/johnnydekk/sounds/581472/) | johnnydekk |
| `dlc_src/beatlab/kits/acoustic-high-tom.mp3` | [rack tom.wav](https://freesound.org/people/karolist/sounds/378681/) | karolist |
| `dlc_src/beatlab/kits/acoustic-low-tom.mp3` | [FLOOR_TOM_PO-12.aif](https://freesound.org/people/jannevse/sounds/669735/) | jannevse |
| `dlc_src/beatlab/kits/acoustic-kick.mp3` | [Acoustic Synth Kick 2](https://freesound.org/people/Hard3eat/sounds/339825/) | Hard3eat |
| `dlc_src/beatlab/kits/acoustic-crash.mp3` | [Cymbal Crash.mp3](https://freesound.org/people/JoMungus/sounds/538194/) | JoMungus |
| `dlc_src/beatlab/kits/acoustic-kick-2.mp3` | [Kick Drum.wav](https://freesound.org/people/Shōtotsu/sounds/689557/) | Shōtotsu |
| `dlc_src/beatlab/kits/acoustic-kick-3.mp3` | [AD Kick.wav](https://freesound.org/people/Sound_Bar_KK/sounds/685865/) | Sound_Bar_KK |
| `dlc_src/beatlab/kits/acoustic-kick-4.mp3` | [acoustic kick.wav](https://freesound.org/people/karolist/sounds/371192/) | karolist |
| `dlc_src/beatlab/kits/acoustic-kick-5.mp3` | [Kick.aif](https://freesound.org/people/timgosden/sounds/58901/) | timgosden |
| `dlc_src/beatlab/kits/acoustic-kick-6.mp3` | [KB_Kick_Acoustic_2.wav](https://freesound.org/people/KaBlazik_Samples/sounds/561007/) | KaBlazik_Samples |
| `dlc_src/beatlab/kits/acoustic-snare-2.mp3` | [acoustic snare.wav](https://freesound.org/people/KEVOY/sounds/82249/) | KEVOY |
| `dlc_src/beatlab/kits/acoustic-snare-3.mp3` | [Accoustica_Snare.wav](https://freesound.org/people/alexthegr81/sounds/256276/) | alexthegr81 |
| `dlc_src/beatlab/kits/acoustic-snare-4.mp3` | [hybrid snare 1 (rezzy)](https://freesound.org/people/eryps/sounds/547162/) | eryps |
| `dlc_src/beatlab/kits/acoustic-snare-5.mp3` | [Hip Hop Snare 1](https://freesound.org/people/muffin3k/sounds/568368/) | muffin3k |
| `dlc_src/beatlab/kits/acoustic-snare-6.mp3` | [Junk Drum Kit: Snare (Single Hit)](https://freesound.org/people/deleted_user_5205523/sounds/340471/) | deleted_user_5205523 |
| `dlc_src/beatlab/kits/acoustic-hat-2.mp3` | [Closed Hi Hat.wav](https://freesound.org/people/karolist/sounds/378377/) | karolist |
| `dlc_src/beatlab/kits/acoustic-hat-3.mp3` | [AD Hat.wav](https://freesound.org/people/Sound_Bar_KK/sounds/685866/) | Sound_Bar_KK |
| `dlc_src/beatlab/kits/acoustic-hat-4.mp3` | [KS HiHat 18 Inch closed.wav](https://freesound.org/people/Uberproduktion/sounds/529538/) | Uberproduktion |
| `dlc_src/beatlab/kits/acoustic-open-hat-2.mp3` | [OpenHatAC.aif](https://freesound.org/people/bdu/sounds/814/) | bdu |
| `dlc_src/beatlab/kits/acoustic-crash-2.mp3` | [Meinl_Byzance_16__Extra_Dry_Thin_Crash_H_5.wav](https://freesound.org/people/ankealtd/sounds/696211/) | ankealtd |
| `dlc_src/beatlab/kits/acoustic-crash-3.mp3` | [crash bell.wav](https://freesound.org/people/lewis/sounds/15575/) | lewis |
| `dlc_src/beatlab/kits/acoustic-high-tom-2.mp3` | [Savannah Rack Tom 2.wav](https://freesound.org/people/xIceCoffeex/sounds/171490/) | xIceCoffeex |
| `dlc_src/beatlab/kits/acoustic-high-tom-3.mp3` | [HR V12 Tom mid](https://freesound.org/people/Uberproduktion/sounds/875604/) | Uberproduktion |
| `dlc_src/beatlab/kits/acoustic-low-tom-2.mp3` | [Savannah Floor Tom .wav](https://freesound.org/people/xIceCoffeex/sounds/171485/) | xIceCoffeex |
| `dlc_src/beatlab/kits/acoustic-rim.mp3` | [acoustic side stick.wav](https://freesound.org/people/KEVOY/sounds/82280/) | KEVOY |
| `dlc_src/beatlab/kits/acoustic-china.mp3` | [cymbal splash hit nearby chinese opera in park.flac](https://freesound.org/people/kyles/sounds/452400/) | kyles |
| `dlc_src/beatlab/kits/percussion-conga.mp3` | [Conga_7.wav](https://freesound.org/people/menegass/sounds/99740/) | menegass |
| `dlc_src/beatlab/kits/percussion-clave.mp3` | [Clave.wav](https://freesound.org/people/PanPiper5/sounds/659912/) | PanPiper5 |
| `dlc_src/beatlab/kits/percussion-tambourine.mp3` | [Headless tambourine 05](https://freesound.org/people/cabled_mess/sounds/352295/) | cabled_mess |
| `dlc_src/beatlab/kits/percussion-shaker.mp3` | [Dime Shaker](https://freesound.org/people/8bitmyketison/sounds/701087/) | 8bitmyketison |
| `dlc_src/beatlab/kits/percussion-triangle.mp3` | [Water Triangle Perc](https://freesound.org/people/modusmogulus/sounds/840699/) | modusmogulus |
| `dlc_src/beatlab/kits/percussion-woodblock.mp3` | [Woodblock-soft.wav](https://freesound.org/people/hollandm/sounds/692828/) | hollandm |
| `dlc_src/beatlab/kits/percussion-cowbell.mp3` | [Cowbell - Tic 03.wav](https://freesound.org/people/RP1312/sounds/350713/) | RP1312 |
| `dlc_src/beatlab/kits/percussion-timbale.mp3` | [ChpYmhKybrdDrms_Timbal_B.aif](https://freesound.org/people/damianespinosa/sounds/697212/) | damianespinosa |
| `dlc_src/beatlab/kits/percussion-bongo.mp3` | [Bongos (LowBongo2.wav)](https://freesound.org/people/sgossner/sounds/375291/) | sgossner |
| `dlc_src/beatlab/kits/percussion-conga-2.mp3` | [Yamaha PSR-36 Conga Low](https://freesound.org/people/Joao_Janz/sounds/477895/) | Joao_Janz |
| `dlc_src/beatlab/kits/percussion-conga-3.mp3` | [Kygo Tropical Conga Percussion Hit](https://freesound.org/people/Cloud-10/sounds/678748/) | Cloud-10 |
| `dlc_src/beatlab/kits/percussion-conga-4.mp3` | [Conga Hi](https://freesound.org/people/deLargeBC/sounds/388434/) | deLargeBC |
| `dlc_src/beatlab/kits/percussion-bongo-2.mp3` | [Bongo2.wav](https://freesound.org/people/menegass/sounds/99752/) | menegass |
| `dlc_src/beatlab/kits/percussion-bongo-3.mp3` | [Bongo4.wav](https://freesound.org/people/menegass/sounds/99754/) | menegass |
| `dlc_src/beatlab/kits/percussion-bongo-4.mp3` | [Bongo3.wav](https://freesound.org/people/menegass/sounds/99753/) | menegass |
| `dlc_src/beatlab/kits/percussion-clave-2.mp3` | [clave1.wav](https://freesound.org/people/collinb1000/sounds/634866/) | collinb1000 |
| `dlc_src/beatlab/kits/percussion-tambourine-2.mp3` | [tambourine shake short 3.aif](https://freesound.org/people/beskhu/sounds/276321/) | beskhu |
| `dlc_src/beatlab/kits/percussion-tambourine-3.mp3` | [Tambourine (tambourine_up_8.wav)](https://freesound.org/people/sgossner/sounds/375729/) | sgossner |
| `dlc_src/beatlab/kits/percussion-shaker-2.mp3` | [Shaker (shake7.wav)](https://freesound.org/people/sgossner/sounds/375638/) | sgossner |
| `dlc_src/beatlab/kits/percussion-shaker-3.mp3` | [Shaker-07](https://freesound.org/people/crosley_bendix/sounds/858024/) | crosley_bendix |
| `dlc_src/beatlab/kits/percussion-triangle-2.mp3` | [Percussion - G5 (Triangle6-HitFM_v2_rr1_Sum.wav)](https://freesound.org/people/sgossner/sounds/373542/) | sgossner |
| `dlc_src/beatlab/kits/percussion-woodblock-2.mp3` | [UI Click Wooden](https://freesound.org/people/Qvantor/sounds/878238/) | Qvantor |
| `dlc_src/beatlab/kits/percussion-cowbell-2.mp3` | [Cowbell_rattle_2.aif](https://freesound.org/people/timgormly/sounds/159763/) | timgormly |
| `dlc_src/beatlab/kits/percussion-timbale-2.mp3` | [Timbale High.wav](https://freesound.org/people/karch/sounds/629425/) | karch |
| `dlc_src/beatlab/kits/percussion-djembe.mp3` | [DJEMBE_LO_2.wav](https://freesound.org/people/domingus/sounds/54018/) | domingus |
| `dlc_src/beatlab/kits/percussion-djembe-2.mp3` | [Djembe_mid_quiet_2.wav](https://freesound.org/people/reflecs/sounds/21906/) | reflecs |
| `dlc_src/beatlab/kits/percussion-djembe-3.mp3` | [Djembe Hit 6 Hi Rim.wav](https://freesound.org/people/carlmartin/sounds/158969/) | carlmartin |
| `dlc_src/beatlab/kits/percussion-cabasa.mp3` | [cabasa front strike.wav](https://freesound.org/people/pinevoc/sounds/473637/) | pinevoc |
| `dlc_src/beatlab/kits/percussion-cabasa-2.mp3` | [Cabasa.wav](https://freesound.org/people/PJCmusic/sounds/676910/) | PJCmusic |
| `dlc_src/beatlab/kits/percussion-agogo.mp3` | [Agogo High3.wav](https://freesound.org/people/BlueCircleSounds/sounds/524026/) | BlueCircleSounds |
| `dlc_src/beatlab/kits/percussion-tabla.mp3` | [water bottle snare desk 17 (tabla splash).wav](https://freesound.org/people/Churd-Tzu/sounds/8846/) | Churd-Tzu |
| `dlc_src/beatlab/kits/percussion-tabla-2.mp3` | [Tabla (Long).wav](https://freesound.org/people/Shōtotsu/sounds/689550/) | Shōtotsu |
| `dlc_src/beatlab/kits/vocal-hey.mp3` | [Hey - Men Shouting together - Jewish Wedding](https://freesound.org/people/khenshom/sounds/527740/) | khenshom |
| `dlc_src/beatlab/kits/vocal-yeah.mp3` | [YEAH.mp3](https://freesound.org/people/johnnypanic/sounds/617625/) | johnnypanic |
| `dlc_src/beatlab/kits/vocal-woo.mp3` | [Woo Hoo](https://freesound.org/people/Rocotilos/sounds/341488/) | Rocotilos |
| `dlc_src/beatlab/kits/vocal-uh.mp3` | [Uh.wav](https://freesound.org/people/Sami_Kullström/sounds/585036/) | Sami_Kullström |
| `dlc_src/beatlab/kits/vocal-let-s-go.mp3` | [lets go.wav](https://freesound.org/people/ashjenx/sounds/132685/) | ashjenx |
| `dlc_src/beatlab/kits/vocal-ah-chop.mp3` | [Ah Yeah 1](https://freesound.org/people/unfa/sounds/155864/) | unfa |
| `dlc_src/beatlab/kits/vocal-oh-chop.mp3` | [oh gah.wav](https://freesound.org/people/Reitanna/sounds/343866/) | Reitanna |
| `dlc_src/beatlab/kits/vocal-hey-2.mp3` | [Men Shouting Hey.wav](https://freesound.org/people/Jace/sounds/57204/) | Jace |
| `dlc_src/beatlab/kits/vocal-hey-3.mp3` | [Trap_Hey](https://freesound.org/people/SVProducties/sounds/390533/) | SVProducties |
| `dlc_src/beatlab/kits/vocal-hey-4.mp3` | [HEY VERY LOW 4.WAV](https://freesound.org/people/metrostock99/sounds/345083/) | metrostock99 |
| `dlc_src/beatlab/kits/vocal-hey-5.mp3` | [Hey Whisper](https://freesound.org/people/qubodup/sounds/849127/) | qubodup |
| `dlc_src/beatlab/kits/vocal-yeah-2.mp3` | [Male_Yeah_02](https://freesound.org/people/Artmasterrich/sounds/345424/) | Artmasterrich |
| `dlc_src/beatlab/kits/vocal-yeah-3.mp3` | [Gordon l Stone In Focus l Yeah - Am](https://freesound.org/people/Stone_in_Focus_FILMish/sounds/866171/) | Stone_in_Focus_FILMish |
| `dlc_src/beatlab/kits/vocal-yeah-4.mp3` | [Oh yeah.wav](https://freesound.org/people/Sami_Kullström/sounds/387947/) | Sami_Kullström |
| `dlc_src/beatlab/kits/vocal-yeah-5.mp3` | [Yeah03.wav](https://freesound.org/people/melisandepope/sounds/572608/) | melisandepope |
| `dlc_src/beatlab/kits/vocal-woo-2.mp3` | [EDM Yell_Woo Dry](https://freesound.org/people/CAT-FOX_ALEX/sounds/867907/) | CAT-FOX_ALEX |
| `dlc_src/beatlab/kits/vocal-woo-3.mp3` | [vox_WOO](https://freesound.org/people/e.noodle/sounds/712756/) | e.noodle |
| `dlc_src/beatlab/kits/vocal-uh-2.mp3` | [Fear - uh ohh](https://freesound.org/people/Sadiquecat/sounds/801391/) | Sadiquecat |
| `dlc_src/beatlab/kits/vocal-uh-3.mp3` | [sempai 'huh'.wav](https://freesound.org/people/Reitanna/sounds/252228/) | Reitanna |
| `dlc_src/beatlab/kits/vocal-ho.mp3` | [male_shout_01.wav](https://freesound.org/people/slamaxu/sounds/509885/) | slamaxu |
| `dlc_src/beatlab/kits/vocal-ho-2.mp3` | [Voice_AdultMale_PainGrunts_09.wav](https://freesound.org/people/MrFossy/sounds/547209/) | MrFossy |
| `dlc_src/beatlab/kits/vocal-ah-chop-2.mp3` | [Frustrated Ahhh 1](https://freesound.org/people/Sadiquecat/sounds/812302/) | Sadiquecat |
| `dlc_src/beatlab/kits/vocal-ah-chop-3.mp3` | [Relief - Ahhh](https://freesound.org/people/Sadiquecat/sounds/801137/) | Sadiquecat |
| `dlc_src/beatlab/kits/vocal-oh-chop-2.mp3` | [Oh-disappointed.wav](https://freesound.org/people/esperar/sounds/170765/) | esperar |
| `dlc_src/beatlab/kits/vocal-oh-chop-3.mp3` | [OH YEAH LOW 4.WAV](https://freesound.org/people/metrostock99/sounds/345086/) | metrostock99 |
| `dlc_src/beatlab/kits/vocal-let-s-go-2.mp3` | [Let's Go (male)](https://freesound.org/people/dastudiospr/sounds/529817/) | dastudiospr |
| `dlc_src/beatlab/kits/vocal-let-s-go-3.mp3` | [Let's go - Man voice](https://freesound.org/people/duducsepel/sounds/761799/) | duducsepel |
| `dlc_src/beatlab/kits/vocal-laugh.mp3` | [Female laugh (short).aif](https://freesound.org/people/thedialogueproject/sounds/565973/) | thedialogueproject |
| `dlc_src/beatlab/kits/vocal-laugh-2.mp3` | [deep laugh chuckle.mp3](https://freesound.org/people/hsmith1986/sounds/458101/) | hsmith1986 |
| `dlc_src/beatlab/kits/vocal-breath.mp3` | [Mr van Gent l Stone In Focus l Breathe - Dm](https://freesound.org/people/Stone_in_Focus_FILMish/sounds/866480/) | Stone_in_Focus_FILMish |
| `dlc_src/beatlab/kits/fx-impact.mp3` | [LOW BIT BOOM](https://freesound.org/people/XHALE303/sounds/535615/) | XHALE303 |
| `dlc_src/beatlab/kits/fx-downlifter.mp3` | [neuro_bass_down1](https://freesound.org/people/Malh007/sounds/852247/) | Malh007 |
| `dlc_src/beatlab/kits/fx-reverse-cymbal.mp3` | [cymbal-reversed-glassy-resonance.wav](https://freesound.org/people/burnttoys/sounds/9523/) | burnttoys |
| `dlc_src/beatlab/kits/fx-vinyl-stop.mp3` | [Vinyl Stop Short](https://freesound.org/people/Qvantor/sounds/881747/) | Qvantor |
| `dlc_src/beatlab/kits/fx-laser.mp3` | [Laser short 2.wav](https://freesound.org/people/Defunct3/sounds/77088/) | Defunct3 |
| `dlc_src/beatlab/kits/fx-riser.mp3` | [Riser sound effect short.wav](https://freesound.org/people/syntheffects/sounds/685256/) | syntheffects |
| `dlc_src/beatlab/kits/fx-air-horn.mp3` | [Airhorn](https://freesound.org/people/jacksonacademyashmore/sounds/414208/) | jacksonacademyashmore |
| `dlc_src/beatlab/kits/fx-riser-2.mp3` | [Riser Hit sfx 019.wav](https://freesound.org/people/AudioPapkin/sounds/511865/) | AudioPapkin |
| `dlc_src/beatlab/kits/fx-riser-3.mp3` | [Riser Hit sfx 029.wav](https://freesound.org/people/AudioPapkin/sounds/511867/) | AudioPapkin |
| `dlc_src/beatlab/kits/fx-riser-4.mp3` | [Riser Hit sfx 020.wav](https://freesound.org/people/AudioPapkin/sounds/511864/) | AudioPapkin |
| `dlc_src/beatlab/kits/fx-impact-2.mp3` | [Boom Explosion](https://freesound.org/people/BennettFilmTeacher/sounds/523783/) | BennettFilmTeacher |
| `dlc_src/beatlab/kits/fx-impact-3.mp3` | [HeavyWobblyImpactHit_16](https://freesound.org/people/Johnny25225/sounds/718005/) | Johnny25225 |
| `dlc_src/beatlab/kits/fx-impact-4.mp3` | [Boom_C_05](https://freesound.org/people/cabled_mess/sounds/350978/) | cabled_mess |
| `dlc_src/beatlab/kits/fx-impact-5.mp3` | [Subterranean Deep Sub-Bass Rumble Drop](https://freesound.org/people/brktkrgll/sounds/856174/) | brktkrgll |
| `dlc_src/beatlab/kits/fx-downlifter-2.mp3` | [xKicks - Downlifter.aif](https://freesound.org/people/ElectroShockNetwork/sounds/331823/) | ElectroShockNetwork |
| `dlc_src/beatlab/kits/fx-downlifter-3.mp3` | [Sweep Down](https://freesound.org/people/alonzow246/sounds/876364/) | alonzow246 |
| `dlc_src/beatlab/kits/fx-reverse-cymbal-2.mp3` | [reverse cymbal.wav](https://freesound.org/people/John Rayson/sounds/23127/) | John Rayson |
| `dlc_src/beatlab/kits/fx-vinyl-stop-2.mp3` | [vinyl record stop, lift needle 08.wav](https://freesound.org/people/TRP/sounds/575239/) | TRP |
| `dlc_src/beatlab/kits/fx-vinyl-stop-3.mp3` | [ok dann mach ich noch mal auf stopp.wav](https://freesound.org/people/ost-soundwerkstatt/sounds/511134/) | ost-soundwerkstatt |
| `dlc_src/beatlab/kits/fx-laser-2.mp3` | [Zap_C_03](https://freesound.org/people/cabled_mess/sounds/351000/) | cabled_mess |
| `dlc_src/beatlab/kits/fx-laser-3.mp3` | [Fantasy Laser Cannon](https://freesound.org/people/JustWatson64/sounds/811935/) | JustWatson64 |
| `dlc_src/beatlab/kits/fx-whoosh.mp3` | [Whoosh 03 (Mouth Fx)](https://freesound.org/people/Flying_Deer_Fx/sounds/369011/) | Flying_Deer_Fx |
| `dlc_src/beatlab/kits/fx-whoosh-2.mp3` | [Two Whooshes!](https://freesound.org/people/TehFireySounder/sounds/866046/) | TehFireySounder |
| `dlc_src/beatlab/kits/fx-whoosh-3.mp3` | [Punch 02 - Whoosh](https://freesound.org/people/velcronator/sounds/733905/) | velcronator |
| `dlc_src/beatlab/kits/fx-whoosh-4.mp3` | [digital_whoosh_hard.wav](https://freesound.org/people/ludvique/sounds/71851/) | ludvique |
| `dlc_src/beatlab/kits/fx-glitch.mp3` | [Glitch17.wav](https://freesound.org/people/Melbourne34/sounds/511583/) | Melbourne34 |
| `dlc_src/beatlab/kits/fx-glitch-2.mp3` | [glitch 1.wav](https://freesound.org/people/detringer/sounds/441966/) | detringer |
| `dlc_src/beatlab/kits/fx-glitch-3.mp3` | [Digital Glitch_v1.wav](https://freesound.org/people/tadaizm/sounds/458065/) | tadaizm |
| `dlc_src/beatlab/kits/fx-siren.mp3` | [dub_siren_lfo_square_short_9](https://freesound.org/people/leonseptavaux/sounds/716153/) | leonseptavaux |

## Pictures of the app

The screenshots and the trailer in `docs/` show album covers, photos and song names that belong to their artists and labels. They are only there to show the app. The lyrics in the video are from "Sharing Is Caring" by Dan Bull, who [gave it to the public domain with CC0](https://creativecommons.org/2012/05/02/musician-dan-bull-reaches-9-on-uk-indie-charts-using-cc0/). He has no connection to this app. The sound effects were made for the video. If something of yours should not be there, write and it goes.


## The voice of the tutorial

`assets/tut_*.mp3` were made with [ElevenLabs](https://elevenlabs.io) (elevenlabs.io), free plan: for non-commercial use, with this credit.
