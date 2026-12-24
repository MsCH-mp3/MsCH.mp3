"""Genre catalog (genres and subgenres), search and a simple genre predictor for MsCH.mp3.

The predictor is a heuristic: it looks for genre words in the title, the channel, the YouTube tags and the description of a song,
and it knows the genre of a few hundred well-known authors. It is a guess, not a fact.
"""
import re

DATA = """
Pop: Dance Pop, Synth-pop, Electropop, Indie Pop, Bedroom Pop, Dream Pop, Art Pop, Teen Pop, Power Pop, Bubblegum Pop, Hyperpop, Pop Rock, Chamber Pop, Sophisti-pop, Europop, Baroque Pop, Jangle Pop, Alt-pop, Dark Pop, Folk Pop, Soft Pop, Adult Contemporary, K-Pop Style Pop, Disco Pop, Funk Pop, Latin Pop, Swedish Pop, Pop Ballad, Pop Soul, Electro Pop Ballad, Female Vocal Pop, Boy Band, Girl Group, Singer Pop
Rock: Classic Rock, Hard Rock, Soft Rock, Progressive Rock, Psychedelic Rock, Garage Rock, Blues Rock, Southern Rock, Glam Rock, Arena Rock, Art Rock, Folk Rock, Surf Rock, Rockabilly, Stoner Rock, Space Rock, Krautrock, Math Rock, Post-Rock, Heartland Rock, Yacht Rock, Noise Rock, Jam Band, Acid Rock, Pub Rock, Country Rock Classic, Funk Rock, Rap Rock, Piano Rock, Symphonic Rock, Instrumental Rock, Power Ballad, Roots Rock, Swamp Rock, Desert Rock, Kraut Pop
Alternative & Indie: Alternative Rock, Indie Rock, Indie Folk, Shoegaze, Britpop, Grunge, Post-Punk, New Wave, Emo, Midwest Emo, Lo-fi Indie, Slowcore, Madchester, Twee Pop, Art Punk, Neo-Psychedelia, Post-Grunge, Post-Punk Revival, Garage Punk Revival, Dream Rock, Sadcore, Indietronica, Nu Gaze, Chamber Folk Indie, Indie Surf, Indie Soul, Brit Indie, College Rock, Gothic Indie, Math Pop, Noise Pop, Cold Wave Indie, Alternative Dance, Neo-Soul Indie
Punk: Pop Punk, Hardcore Punk, Skate Punk, Street Punk, Oi!, Anarcho-Punk, Ska Punk, Folk Punk, Horror Punk, Crust Punk, Riot Grrrl, Post-Hardcore, Melodic Hardcore, Straight Edge, Cowpunk, Celtic Punk, Emo Pop, Screamo, Powerviolence, Proto-Punk, Punk Rock, Gypsy Punk Style, Easycore, Synth Punk, Garage Punk, Queercore
Metal: Heavy Metal, Thrash Metal, Death Metal, Black Metal, Doom Metal, Power Metal, Progressive Metal, Symphonic Metal, Folk Metal, Viking Metal, Nu Metal, Metalcore, Deathcore, Groove Metal, Sludge Metal, Stoner Metal, Gothic Metal, Industrial Metal, Speed Metal, Melodic Death Metal, Djent, Glam Metal, Technical Death Metal, Funeral Doom, Post-Metal, Blackgaze, Drone Metal, Grindcore, Mathcore, Neoclassical Metal, Atmospheric Black Metal, Pagan Metal, Melodic Metalcore, Alternative Metal, Rap Metal, Southern Metal, NWOBHM, Traditional Doom, Cybergrind, Brutal Death Metal, Folk Black Metal, Space Metal
Hip-Hop: Boom Bap, Trap, Drill, UK Drill, Brooklyn Drill, Cloud Rap, Emo Rap, Conscious Hip-Hop, Gangsta Rap, West Coast Hip-Hop, East Coast Hip-Hop, Southern Hip-Hop, Crunk, Hyphy, Mumble Rap, Old School Hip-Hop, Jazz Rap, Alternative Hip-Hop, Underground Hip-Hop, Horrorcore, G-Funk, Memphis Rap, Chopped and Screwed, Pop Rap, Abstract Hip-Hop, Rage Rap, Plugg, Pluggnb, Grime, Trap Soul, Afro Trap, Melodic Rap, Experimental Hip-Hop, Nerdcore, Christian Hip-Hop, Battle Rap, Political Hip-Hop, Midwest Hip-Hop, Dirty South, Mafioso Rap, Latin Hip-Hop, Jersey Drill, Sample Drill, Lyrical Rap, Freestyle Rap, Cypher, Gospel Rap, Turntablism, Hardcore Hip-Hop
R&B & Soul: Contemporary R&B, Neo-Soul, Alternative R&B, Quiet Storm, New Jack Swing, Classic Soul, Northern Soul, Southern Soul, Motown, Psychedelic Soul, Blue-Eyed Soul, Smooth Soul, PBR&B, Slow Jam, Urban Contemporary, Doo-Wop, Retro Soul, Soul Blues, Deep Soul, Gospel Soul, Philly Soul, Memphis Soul, Chicago Soul, Hip-Hop Soul, Trap R&B, Bedroom R&B, 90s R&B, Vocal Group R&B
Funk & Disco: Funk, P-Funk, Funk Rock Groove, Disco, Nu-Disco, Italo Disco, Eurodisco, Boogie, Electro-Funk, Jazz-Funk, Go-Go, Afrofunk, Funk Metal, Cosmic Disco, Hi-NRG, Space Disco, Disco Funk, Slap Funk, Minneapolis Sound, Funk Soul Brothers, Modern Funk, Synth Funk, Acid Funk
Electronic: Electro, Synthwave, Retrowave, Darksynth, Outrun, Vaporwave, Future Funk, Chillwave, IDM, Glitch, Electronica, Downtempo, Trip-Hop, Big Beat, Breakbeat, Electroclash, EBM, Future Bass, Wave, Complextro, Moombahton, Future Garage, UK Garage, Speed Garage, 2-Step, Bassline, Jersey Club, Baltimore Club, Footwork, Juke, Ghetto House, Kuduro, Electro Swing, Chiptune, Bitpop, Nintendocore, Fidget House, Brostep, Eurodance, Italodance, Hands Up, Nightcore, Synthpop Revival, Dream Trance Pop, Neurofunk Pop, Leftfield, Braindance, Acid Breaks, Electro Funk Revival, Hi-Tech Electro, Cyberpunk Electronic, Sci-Fi Synth, Melodic Electronic, Progressive Electronic, Experimental Electronic, Electropunk, Skwee, Tropical Bass, Latin Electronic, Balkan Electronic, Slavic Electronic
House: Deep House, Tech House, Progressive House, Electro House, Tropical House, Acid House, Chicago House, Funky House, Future House, Bass House, Afro House, Melodic House, Minimal House, Latin House, Soulful House, Big Room, Slap House, Piano House, French House, Jackin House, Organic House, Lo-fi House, Microhouse, Vocal House, Dutch House, Balearic Beat, Handbag House, Diva House, Garage House, Disco House, Hard Bounce, Amapiano House, Brazilian Bass, Mainstage House, Stadium House, Indie Dance, Nu-Disco House, Deep Tech, Sunset House
Techno: Detroit Techno, Minimal Techno, Acid Techno, Hard Techno, Industrial Techno, Dub Techno, Melodic Techno, Peak Time Techno, Ambient Techno, Berlin Techno, Schranz, Hypnotic Techno, Tribal Techno, Raw Techno, Bleep Techno, Dark Techno, Birmingham Techno, Driving Techno, Warehouse Techno, Hardgroove, Techno Trance, Rave Techno, Electro Techno, Afro Techno, High-Tech Minimal
Trance: Progressive Trance, Uplifting Trance, Psytrance, Goa Trance, Full-On, Dark Psytrance, Hi-Tech Psytrance, Tech Trance, Vocal Trance, Acid Trance, Hard Trance, Balearic Trance, Trouse, Euro-Trance, Dream Trance, Suomisaundi, Forest Psytrance, Psybient, Orchestral Uplifting Trance, Classic Trance, Trance Anthems, Psychedelic Trance, Nitzhonot, Ambient Trance, Emotional Trance, Epic Trance, Tranceposition
Drum & Bass: Liquid Drum & Bass, Neurofunk, Jump-Up, Jungle, Techstep, Darkstep, Hardstep, Drumfunk, Minimal DnB, Atmospheric DnB, Sambass, Ragga Jungle, Crossbreed, Intelligent DnB, Dancefloor DnB, Drill'n'Bass, Rollers, Halftime DnB, Jazzstep, Funkstep, Clownstep, Darkside DnB, Deep DnB, Soulful DnB, Vocal DnB, Old School Jungle
Dubstep & Bass: Dubstep, Riddim, Deep Dubstep, Melodic Dubstep, Tearout, Trap EDM, Glitch Hop, Wonky, Drumstep, Bass Music, Halftime, Purple Sound, Experimental Bass, Chillstep, Colour Bass, Hybrid Trap, Post-Dubstep, Midtempo Bass, UK Bass, Heavy Bass, Wubs, Gaming Dubstep, Future Riddim, Dubstep Remix
Hardcore & Hard Dance: Gabber, Happy Hardcore, UK Hardcore, Hardstyle, Rawstyle, Euphoric Hardstyle, Frenchcore, Uptempo Hardcore, Speedcore, Terrorcore, Breakcore, Hard House, Jumpstyle, Makina, Early Hardstyle, Industrial Hardcore, Mainstream Hardcore, Darkcore, Nu Style Gabber, Psycore, Hard Dance, Lento Violento, Raw Hardstyle, Hardcore Techno, Dutch Hardcore, Hakke
Ambient & Chill: Ambient, Dark Ambient, Drone, Space Ambient, Chillout, Lounge, New Age, Meditation, Nature Sounds, Healing Music, Sleep Music, Ambient Dub, Cinematic Ambient, Ethereal, Dreamscape, Isolationism, Zen, Yoga Music, Relaxing Piano, Deep Listening, Ambient Pop, Ambient Techno Chill, Calm Instrumental, Spa Music, Soundscape, White Noise, Rain Sounds, Binaural Beats
Lo-fi & Study: Lofi Beats, Chillhop, Study Beats, Jazzhop, Lo-fi Jazz, Lo-fi Chill, Coffee Shop, Rainy Lofi, Lofi Piano, Sleepy Lofi, Bedroom Beats, Lofi Cover, Lofi Anime, Focus Music, Concentration Music, Productivity Beats, Lofi Girl Style, Lofi Guitar, Lofi Rap, Lofi Remix, Nostalgic Lofi, Late Night Lofi, Lofi Gaming, Study With Me
Folk & Acoustic: Folk, Contemporary Folk, Traditional Folk, Singer-Songwriter, Americana, Bluegrass, Celtic, Anti-Folk, Freak Folk, Neofolk, Appalachian Folk, Acoustic Pop, Acoustic Guitar, Fingerstyle, Nordic Folk, Folk Revival, Sea Shanty, Irish Folk, Scottish Folk, Protest Song, Pagan Folk, Medieval Folk, Stomp and Holler, Campfire Folk, Acoustic Covers, Unplugged, Cowboy Songs, Lullaby Folk
Country: Classic Country, Outlaw Country, Country Pop, Honky Tonk, Bro-Country, Alt-Country, Red Dirt, Texas Country, Nashville Sound, Western Swing, Contemporary Country, Country Folk, Truck Driving Country, Neotraditional Country, Gothic Country, Country Blues, Hillbilly, Cajun, Country Ballad, Country Gospel, Country Rap, Bakersfield Sound, Progressive Country, Rodeo Country
Jazz: Bebop, Cool Jazz, Hard Bop, Modal Jazz, Free Jazz, Jazz Fusion, Smooth Jazz, Acid Jazz, Swing, Big Band, Dixieland, Latin Jazz, Gypsy Jazz, Vocal Jazz, Nu Jazz, Soul Jazz, Post-Bop, Avant-Garde Jazz, Ragtime, Third Stream, Spiritual Jazz, Contemporary Jazz, Trad Jazz, Jazz Piano, Jazz Guitar, Crossover Jazz, Jazz Ballads, Jazz Standards, Jazz Trio, Jazz Quartet, Jazz Saxophone, Jazz Trumpet, Cafe Jazz, Jazz Lounge, Bossa Jazz, Hot Jazz, West Coast Jazz, Chicago Jazz
Blues: Delta Blues, Chicago Blues, Electric Blues, Texas Blues, Piedmont Blues, Jump Blues, Acoustic Blues, Modern Blues, Swamp Blues, British Blues, Memphis Blues, Boogie-Woogie, Gospel Blues, Hill Country Blues, Harmonica Blues, Slide Guitar Blues, Blues Ballad, Urban Blues, Classic Female Blues, Blues Jam, New Orleans Blues, Zydeco Blues
Classical: Baroque, Classical Period, Romantic, Modern Classical, Contemporary Classical, Minimalism, Opera, Chamber Music, Symphony, Concerto, Piano Classical, String Quartet, Choral, Gregorian Chant, Renaissance, Medieval Music, Impressionism, Neoclassical, Orchestral, Solo Piano, Waltz, Sonata, Early Music, Art Song, Crossover Classical, Post-Minimalism, Serialism, Operetta, Requiem, Cello Music, Violin Music, Harp Music, Organ Music, Classical Guitar, Ballet Music, Overture, Nocturne, Etude, Prelude
Soundtrack & Score: Film Score, Video Game Music, Anime Soundtrack, Epic Orchestral, Trailer Music, Musical Theatre, Cinematic, Fantasy Score, Horror Soundtrack, Sci-Fi Score, Western Score, Disney Songs, Studio Ghibli, TV Themes, Epic Hybrid, Spy Theme, JRPG Soundtrack, Cyberpunk Soundtrack, Tavern Music, Boss Battle Music, Retro Game Music, Indie Game Soundtrack, Visual Novel Music, Documentary Score, Superhero Theme, Fantasy RPG Music, Medieval Fantasy
Latin: Reggaeton, Latin Trap, Salsa, Bachata, Merengue, Cumbia, Bossa Nova, Samba, Tango, Bolero, Mariachi, Ranchera, Banda, Norteno, Corridos Tumbados, Regional Mexican, Latin Rock, Vallenato, Old School Reggaeton, Dembow, Tropical, Mambo, Cha-Cha-Cha, Timba, Son Cubano, Forro, Sertanejo, MPB, Pagode, Axe, Baile Funk, Tropicalia, Chicha, Cumbia Villera, Latin Alternative, Nueva Cancion, Flamenco, Rumba, Tejano, Perreo, Champeta, Latin Ballad, Reggaeton Romantico, Salsa Romantica, Funk Carioca, Brazilian Pop, Bossa Lounge, Duranguense, Grupera, Trap Latino, Latin Urban
Reggae & Dancehall: Roots Reggae, Dancehall, Dub, Ska, Rocksteady, Lovers Rock, Reggae Fusion, Reggae Rock, Ragga, Soca, Calypso, Zouk, Raggamuffin, Digital Dancehall, Reggae Pop, Two-Tone Ska, Skinhead Reggae, Dub Poetry, Afro Dancehall, Kompa, Mento, Modern Reggae, Reggae Covers, Third Wave Ska, Ska Revival
Afro: Afrobeats, Afro Pop, Amapiano, Afro-Soul, Highlife, Afrobeat, Juju, Fuji, Gqom, Kwaito, Bongo Flava, Genge, Coupe-Decale, Soukous, Mbalax, Benga, Hiplife, Azonto, Afro-Fusion, Gengetone, Makossa, Rumba Congolaise, Marrabenta, Kizomba, Semba, Maskandi, Mbaqanga, Afro Swing, Naija Street Pop, Alte, Chimurenga, Township Jive, Afro Gospel, Desert Blues, Afro Rnb, Afro Drill, Gospel Amapiano, Private School Amapiano, Bacardi, Ethio-Jazz, Tuareg Blues
Asian Pop: K-Pop, K-Hip-Hop, K-R&B, K-Rock, Trot, Korean Ballad, J-Pop, J-Rock, City Pop, Visual Kei, Vocaloid, Shibuya-kei, Anime Opening, Enka, Idol Pop, C-Pop, Cantopop, Mandopop, Taiwanese Pop, T-Pop, V-Pop, Indo Pop, Japanese Hip-Hop, Japanese Metal, Eurobeat, Kayokyoku, Idol Metal, Utaite, Denpa, Touhou, Doujin Music, J-Rap, K-Indie, Korean OST, Anime Ending, Japanese Jazz, Japanese Ambient, Mongolian Pop, Philippine Pop, Thai Pop, Chinese Rock, Hokkien Pop
Indian & South Asian: Bollywood, Hindustani Classical, Carnatic, Bhangra, Punjabi Pop, Ghazal, Qawwali, Filmi, Indi-Pop, Indian Indie, Tollywood, Kollywood, Sufi, Bhajan, Desi Hip-Hop, Pakistani Pop, Bengali Pop, Rabindra Sangeet, Baul, Thumri, Kirtan, Garba, Marathi Pop, Nepali Pop, Sitar Music, Tamil Pop, Malayalam Songs, Telugu Songs, Bollywood Romance, Bollywood Dance, Sri Lankan Pop
Middle Eastern & North African: Arabic Pop, Rai, Khaleeji, Mizrahi, Turkish Pop, Arabesque, Anatolian Rock, Persian Pop, Gnawa, Chaabi, Mahraganat, Dabke, Oud, Maqam, Israeli Pop, Kurdish Folk, Turkish Folk, Fasil, Persian Classical, Andalusian Classical, Lebanese Pop, Egyptian Pop, Moroccan Pop, Turkish Rap, Arabic Hip-Hop, Persian Hip-Hop, Anatolian Psych, Turkish Arabesk Rap
Slavic & Eastern European: Ukrainian Pop, Ukrainian Folk, Ukrainian Hip-Hop, Ukrainian Rock, Russian Pop, Russian Rock, Russian Hip-Hop, Russian Chanson, Bard Music, Soviet Pop, Soviet Synth, Polish Pop, Polish Hip-Hop, Czech Pop, Balkan Pop, Turbo-Folk, Chalga, Manele, Disco Polo, Estrada, Kolomyika, Cossack Songs, Balkan Brass, Klezmer, Hutsul Folk, Ukrainian Ethno, Ukrainian Indie, Belarusian Folk, Slavic Folk, Romanian Pop, Hungarian Folk, Post-Soviet Wave, Russian Metal, Ukrainian Punk, Polka, Sevdalinka, Ukrainian Rap, Ukrainian Electronic, Russian Indie, Soviet Rock, Ukrainian Patriotic Songs, Ukrainian Lullabies, Ukrainian Dance, Russian Folk, Russian Rap Battle, Ukrainian Estrada, Ukrainian Rock Ballad, Serbian Pop, Croatian Pop, Bulgarian Pop, Czech Rock, Slovak Folk, Lithuanian Folk, Latvian Pop, Estonian Pop, Georgian Folk, Armenian Pop, Kazakh Pop
European Folk & Traditional: Fado, Irish Traditional, Schlager, Chanson Francaise, Italian Pop, Cantautori, Greek Laiko, Rebetiko, Sirtaki, Gaelic Folk, Yodel, Volksmusik, Tarantella, Neapolitan Song, Alpine Folk, Joik, Csardas, Balkan Folk, Breton Music, Basque Folk, Galician Folk, Dutch Levenslied, Dansband, Finnish Tango, Eurovision Pop, Swedish Folk, Norwegian Folk, Spanish Pop, Portuguese Pop, German Pop, French Pop, Italian Rap, French Rap, German Rap, Spanish Rap, Neue Deutsche Welle, Italo Pop, Chanson Realiste, Musette, Accordion Music
World & Traditional: Gamelan, Throat Singing, Native American, Andean Folk, Hawaiian, Polynesian, Didgeridoo, Balinese, Tuvan, African Drumming, Pacific Island, Inuit, Peruvian Folk, Mongolian Folk, Chinese Traditional, Guzheng, Japanese Traditional, Pansori, Thai Luk Thung, Mor Lam, Dangdut, Keroncong, OPM, Kundiman, Taiko, Shamisen, Erhu, Sitar World, Steel Drum, Panpipes, Bagpipes, Ethnic Fusion, World Fusion, World Beat, Tribal Ambient
Gospel & Christian: Gospel, Contemporary Christian, Christian Rock, Worship, Praise & Worship, Southern Gospel, Black Gospel, Gospel Choir, Spirituals, Hymns, Christian Metal, Christian Pop, Contemporary Gospel, Urban Gospel, Bluegrass Gospel, Christian Rap, Christian Ballad, Orthodox Chant, Church Choir, Christian Lullabies, Taize, Christian Acoustic, Catholic Hymns, Slavic Christian
Goth & Dark: Gothic Rock, Darkwave, Coldwave, Deathrock, Ethereal Wave, Neoclassical Darkwave, Dark Folk, Industrial Rock, Cyber Goth, Witch House, Death Industrial, Power Electronics, Dark Cabaret, Martial Industrial, Dungeon Synth, Dark Synthpop, Gothic Country Dark, Medieval Darkwave, Post-Punk Goth, Batcave, Gothic Americana, Horror Synth, Dark Electro, Dark Pop Goth, Vampire Music
Industrial & Experimental: Industrial, Noise, Harsh Noise, Musique Concrete, Avant-Garde, Free Improvisation, Sound Art, Electroacoustic, Experimental Rock, No Wave, Neue Deutsche Harte, Aggrotech, Futurepop, Plunderphonics, Tape Music, Microtonal, Spectral Music, Sound Collage, Circuit Bending, Glitchcore, Digicore, Deconstructed Club, Art Noise, Minimal Wave, Krautrock Experimental, Free Folk, Hauntology, Field Recording, Generative Music, Algorave, Modular Synth
Easy Listening & Oldies: Easy Listening, Exotica, Space Age Pop, Crooner, Traditional Pop, Swing Revival, Rat Pack, Oldies, 50s Rock'n'Roll, 60s Pop, 70s Pop, 80s Pop, 90s Pop, 2000s Pop, Girl Groups, Beat Music, Merseybeat, Skiffle, Tin Pan Alley, Vaudeville, Barbershop, Muzak, Light Orchestra, Beach Music, 70s Soft Rock, 80s Rock, 90s Rock, 2000s Rock, 80s Synth, 90s Eurodance, 2000s Hip-Hop, 2010s Pop, Doo-Wop Oldies, Retro Pop, Nostalgia Hits, Soviet Estrada Oldies, Italian Oldies, French Oldies
Dance & Party: Party Hits, Club Mix, Remix, Mashup, Bootleg, Dance Remix, Festival Anthems, Pool Party, Wedding Dance, Karaoke Hits, Latin Party, Afro Party, 90s Dance, 2000s Club, Dancefloor Classics, After Hours, Rave, Old Skool Rave, Breakbeat Hardcore, Bar Hits, Birthday Party Hits, Road Trip Singalong, Summer Party, House Party, College Party, Throwback Party, Tiktok Dance, Twerk, Bounce, Afro Dance
Phonk & Drift: Phonk, Drift Phonk, Brazilian Phonk, Cowbell Phonk, House Phonk, Memphis Phonk, Aggressive Phonk, Slowed + Reverb, Sped Up, Russian Phonk, Dark Phonk, Atmospheric Phonk, Gym Phonk, Phonk Metal, Funk Mandelao, Funk Automotivo, Funk Ostentacao, Car Music, Bass Boosted, Street Racing Music, Wave Phonk, Hard Phonk, Phonk Remix, Autotune Phonk, Phonk Rap
Instrumental & Beats: Instrumental Hip-Hop, Beats, Type Beat, Piano Instrumental, Guitar Instrumental, Acoustic Instrumental, Orchestral Instrumental, Backing Tracks, Karaoke Instrumental, Cinematic Instrumental, Drum Solo, Bass Solo, Jazz Instrumental, Rock Instrumental, Epic Instrumental, Study Instrumental, Boom Bap Beats, Trap Beats, Drill Beats, R&B Beats, Free Beats, Sample Packs Style, Violin Instrumental, Saxophone Instrumental, Flute Instrumental, Synth Instrumental
Kids & Family: Childrens Songs, Nursery Rhymes, Disney Family Songs, Lullabies, Family Singalong, Educational Songs, Cartoon Themes, Kids Dance, Baby Sleep Music, Campfire Songs, Preschool Songs, Bedtime Stories Music, Kids Rock, Kids Pop, School Songs, Ukrainian Kids Songs, Russian Kids Songs, Fairy Tale Music
Comedy & Novelty: Comedy Songs, Parody Songs, Novelty Songs, Meme Music, Internet Memes, Viral Hits, Tiktok Songs, Funny Songs, Anime Memes, Sped Up Tiktok, Skit Songs, Weird Music, Cringe Classics, Rickroll Era, Gaming Memes, YouTube Poop Music, Eurobeat Memes, Cartoon Songs
Moods & Occasions: Happy, Sad, Chill, Party Mood, Workout, Focus, Romantic, Road Trip, Night Drive, Morning Energy, Gaming Mood, Rainy Day, Throwback, Summer Vibes, Sleep, Study Mood, Motivation, Heartbreak, Nostalgia, Feel Good, Dark Mood, Angry, Epic Mood, Wedding, Christmas, Halloween, New Year, Valentines, Autumn Vibes, Winter Vibes, Cooking, Cleaning, Gym Pump, Meditation Mood, Late Night, Sunday Morning, Walking, Running, Coding, Reading
"""

# short words that appear in many titles: they count for less
GENERIC = {"pop", "rock", "dance", "folk", "classical", "world", "beats", "club", "remix", "happy", "sad", "chill", "focus", "sleep",
           "gospel", "jazz", "blues", "party hits", "instrumental", "trap", "funk", "soul", "metal", "punk", "tropical", "wave",
           "noise", "swing", "oldies", "kids", "workout", "romantic", "motivation", "walking", "running", "coding", "reading",
           "cooking", "cleaning", "epic mood", "angry", "nostalgia", "feel good", "wedding", "christmas", "halloween", "bounce",
           "twerk", "rave", "lounge", "ambient", "dub", "electro", "tango", "salsa", "samba", "trot", "opera", "film score"}

GENRE_ALIASES = {
    "Hip-Hop": ["hip hop", "hiphop", "rap", "rapper", "rap music"],
    "R&B & Soul": ["rnb", "r and b", "rhythm and blues", "soul music"],
    "Electronic": ["edm", "electronic music", "electronica", "dance music"],
    "Drum & Bass": ["dnb", "drum n bass", "drum and bass", "drumandbass", "d n b"],
    "Dubstep & Bass": ["dubstep", "bass music"],
    "Hardcore & Hard Dance": ["hard dance", "hardcore techno"],
    "Asian Pop": ["kpop", "k pop", "jpop", "j pop", "cpop", "c pop", "korean pop", "japanese pop", "anime"],
    "Latin": ["latino", "latina", "musica latina", "reggaeton"],
    "Soundtrack & Score": ["ost", "soundtrack", "original soundtrack", "score", "game music", "vgm", "film music", "movie music"],
    "Lo-fi & Study": ["lofi", "lo fi", "lofi hip hop", "chillhop", "study music"],
    "Slavic & Eastern European": ["ukrainian", "russian", "ukraine", "belarusian", "polish music", "balkan", "українська", "україна", "русская", "русский", "російська"],
    "Indian & South Asian": ["bollywood", "hindi", "punjabi", "indian music", "tamil"],
    "Middle Eastern & North African": ["arabic", "turkish", "persian", "arab music"],
    "Gospel & Christian": ["christian", "worship", "church"],
    "Classical": ["symphony", "orchestra", "concerto", "sonata", "classical music"],
    "Ambient & Chill": ["chillout", "relaxing", "relax", "meditation"],
    "Alternative & Indie": ["indie", "alternative", "alt rock"],
    "Folk & Acoustic": ["acoustic", "unplugged"],
    "Easy Listening & Oldies": ["oldies", "retro", "vintage", "70s", "80s", "90s"],
    "Reggae & Dancehall": ["reggae"],
    "Goth & Dark": ["goth", "gothic"],
    "Industrial & Experimental": ["experimental"],
    "Phonk & Drift": ["phonk", "drift"],
    "Dance & Party": ["party", "club"],
    "Metal": ["heavy metal"],
    "Funk & Disco": ["disco", "funk"],
    "Kids & Family": ["kids", "children", "nursery"],
    "European Folk & Traditional": ["schlager", "chanson", "fado"],
    "World & Traditional": ["world music", "ethnic"],
}

SUB_ALIASES = {
    "K-Pop": ["kpop", "k pop"], "J-Pop": ["jpop", "j pop"], "C-Pop": ["cpop", "c pop"], "K-Hip-Hop": ["k hip hop", "korean hip hop"],
    "Lofi Beats": ["lofi hip hop", "lofi", "lo fi"], "Gabber": ["gabba"], "Psytrance": ["psy trance", "psychedelic trance"],
    "Dubstep": ["dub step"], "Video Game Music": ["vgm", "game ost", "game soundtrack", "video game soundtrack"],
    "Anime Soundtrack": ["anime ost", "anime soundtrack"], "Anime Opening": ["anime op", "anime opening"], "Film Score": ["film music", "movie score", "movie soundtrack"],
    "Slowed + Reverb": ["slowed reverb", "slowed and reverb", "slowed"], "Sped Up": ["sped up", "speed up", "speedup"],
    "Drift Phonk": ["drift"], "Synthwave": ["synth wave", "retro wave"], "Vaporwave": ["vapor wave"], "Boom Bap": ["boombap"],
    "UK Drill": ["uk drill"], "Drill": ["drill rap"], "Trap": ["trap music"], "Reggaeton": ["reggaeton", "reggaetón"],
    "Bossa Nova": ["bossanova"], "Hardstyle": ["hard style"], "Synth-pop": ["synthpop", "synth pop"], "Pop Punk": ["poppunk"],
    "Nu Metal": ["numetal"], "Hip-Hop Soul": ["hip hop soul"], "Neo-Soul": ["neo soul", "neosoul"], "Lo-fi Jazz": ["lofi jazz"],
    "City Pop": ["citypop", "シティポップ"], "Vocaloid": ["ボカロ", "初音ミク", "hatsune miku"], "Chiptune": ["8 bit", "8bit", "chip tune"],
    "Eurodance": ["euro dance"], "Eurobeat": ["euro beat"], "Nightcore": ["night core"], "Trip-Hop": ["trip hop", "triphop"],
    "Chopped and Screwed": ["chopped screwed", "screwed and chopped"], "Rage Rap": ["rage", "rage beat"], "Emo Rap": ["emo trap"],
    "Phonk": ["фонк"], "Disco Polo": ["disco polo"], "Ukrainian Pop": ["українська поп", "укр поп"], "Ukrainian Rock": ["український рок", "укр рок"],
    "Ukrainian Folk": ["українська народна", "укр народна"], "Russian Rock": ["русский рок"], "Russian Pop": ["русский поп", "русская эстрада"],
    "Russian Hip-Hop": ["русский рэп", "русский реп", "рэп"], "Ukrainian Hip-Hop": ["український реп", "укр реп"], "Russian Chanson": ["шансон"],
    "Bard Music": ["бардовская", "авторская песня"], "Hutsul Folk": ["гуцул"], "Klezmer": ["klezmer"], "Bollywood": ["bollywood songs", "hindi songs"],
    "Schlager": ["schlager"], "Gospel": ["gospel music"], "Classic Rock": ["classic rock"], "Heavy Metal": ["heavy metal"],
}

# a few hundred well-known authors: "author=Genre>Subgenre"
ARTISTS = """
queen=Rock>Arena Rock; the beatles=Rock>Classic Rock; led zeppelin=Rock>Hard Rock; pink floyd=Rock>Progressive Rock; ac/dc=Rock>Hard Rock; guns n' roses=Rock>Hard Rock
nirvana=Alternative & Indie>Grunge; pearl jam=Alternative & Indie>Grunge; soundgarden=Alternative & Indie>Grunge; radiohead=Alternative & Indie>Alternative Rock
arctic monkeys=Alternative & Indie>Indie Rock; the strokes=Alternative & Indie>Indie Rock; the killers=Alternative & Indie>Alternative Rock; coldplay=Alternative & Indie>Alternative Rock
imagine dragons=Alternative & Indie>Alternative Rock; twenty one pilots=Alternative & Indie>Alternative Rock; oasis=Alternative & Indie>Britpop; blur=Alternative & Indie>Britpop
the cure=Alternative & Indie>New Wave; joy division=Alternative & Indie>Post-Punk; the smiths=Alternative & Indie>Indie Rock; my bloody valentine=Alternative & Indie>Shoegaze; slowdive=Alternative & Indie>Shoegaze
mgmt=Alternative & Indie>Neo-Psychedelia; tame impala=Alternative & Indie>Neo-Psychedelia; mac demarco=Alternative & Indie>Lo-fi Indie; mitski=Alternative & Indie>Indie Rock
bon iver=Alternative & Indie>Indie Folk; fleet foxes=Alternative & Indie>Indie Folk; phoebe bridgers=Alternative & Indie>Indie Folk; sufjan stevens=Alternative & Indie>Indie Folk
my chemical romance=Alternative & Indie>Emo; clairo=Pop>Bedroom Pop; beabadoobee=Pop>Bedroom Pop; cocteau twins=Pop>Dream Pop; beach house=Pop>Dream Pop
taylor swift=Pop>Folk Pop; dua lipa=Pop>Dance Pop; ariana grande=Pop>Dance Pop; katy perry=Pop>Dance Pop; britney spears=Pop>Dance Pop; madonna=Pop>Dance Pop; michael jackson=Pop>Dance Pop
lady gaga=Pop>Electropop; sia=Pop>Electropop; billie eilish=Pop>Dark Pop; lana del rey=Pop>Dark Pop; olivia rodrigo=Pop>Teen Pop; justin bieber=Pop>Teen Pop; backstreet boys=Pop>Boy Band
nsync=Pop>Boy Band; spice girls=Pop>Girl Group; abba=Pop>Europop; harry styles=Pop>Soft Pop; ed sheeran=Folk & Acoustic>Acoustic Pop; bruno mars=Pop>Funk Pop; doja cat=Pop>Dance Pop
depeche mode=Pop>Synth-pop; a-ha=Pop>Synth-pop; pet shop boys=Pop>Synth-pop; eurythmics=Pop>Synth-pop; kate bush=Pop>Art Pop; bjork=Electronic>Electronica
the weeknd=R&B & Soul>Alternative R&B; sza=R&B & Soul>Alternative R&B; frank ocean=R&B & Soul>Alternative R&B; beyonce=R&B & Soul>Contemporary R&B; usher=R&B & Soul>Contemporary R&B
aaliyah=R&B & Soul>Contemporary R&B; rihanna=Pop>Dance Pop; amy winehouse=R&B & Soul>Retro Soul; adele=R&B & Soul>Blue-Eyed Soul; aretha franklin=R&B & Soul>Classic Soul
marvin gaye=R&B & Soul>Motown; stevie wonder=R&B & Soul>Motown; otis redding=R&B & Soul>Southern Soul; al green=R&B & Soul>Southern Soul
prince=Funk & Disco>Minneapolis Sound; james brown=Funk & Disco>Funk; earth wind & fire=Funk & Disco>Funk; parliament=Funk & Disco>P-Funk; chic=Funk & Disco>Disco; bee gees=Funk & Disco>Disco; donna summer=Funk & Disco>Disco
eminem=Hip-Hop>Midwest Hip-Hop; 2pac=Hip-Hop>West Coast Hip-Hop; notorious b.i.g.=Hip-Hop>East Coast Hip-Hop; kendrick lamar=Hip-Hop>Conscious Hip-Hop; drake=Hip-Hop>Pop Rap; travis scott=Hip-Hop>Trap
future=Hip-Hop>Trap; migos=Hip-Hop>Trap; 21 savage=Hip-Hop>Trap; lil uzi vert=Hip-Hop>Rage Rap; playboi carti=Hip-Hop>Rage Rap; juice wrld=Hip-Hop>Emo Rap; xxxtentacion=Hip-Hop>Emo Rap
lil peep=Hip-Hop>Emo Rap; kanye west=Hip-Hop>Alternative Hip-Hop; ye=Hip-Hop>Alternative Hip-Hop; jay-z=Hip-Hop>East Coast Hip-Hop; nas=Hip-Hop>Boom Bap; wu-tang clan=Hip-Hop>Boom Bap; mf doom=Hip-Hop>Underground Hip-Hop
tyler, the creator=Hip-Hop>Alternative Hip-Hop; kid cudi=Hip-Hop>Melodic Rap; post malone=Hip-Hop>Melodic Rap; pop smoke=Hip-Hop>Brooklyn Drill; central cee=Hip-Hop>UK Drill; stormzy=Hip-Hop>Grime; skepta=Hip-Hop>Grime
dr. dre=Hip-Hop>G-Funk; snoop dogg=Hip-Hop>G-Funk; 50 cent=Hip-Hop>Gangsta Rap; yung lean=Hip-Hop>Cloud Rap; nujabes=Hip-Hop>Jazz Rap; death grips=Hip-Hop>Experimental Hip-Hop
kordhell=Phonk & Drift>Drift Phonk; dvrst=Phonk & Drift>Drift Phonk; interworld=Phonk & Drift>Drift Phonk; hensonn=Phonk & Drift>Drift Phonk; ghostemane=Phonk & Drift>Phonk
daft punk=House>French House; deadmau5=House>Progressive House; avicii=House>Progressive House; martin garrix=House>Big Room; calvin harris=House>Electro House; alan walker=House>Progressive House
solomun=House>Melodic House; tale of us=House>Melodic House; rufus du sol=House>Melodic House; disclosure=Electronic>UK Garage; fred again..=Electronic>Electronica; four tet=Electronic>Electronica
odesza=Electronic>Electronica; porter robinson=Electronic>Future Bass; flume=Electronic>Future Bass; marshmello=Electronic>Future Bass; kavinsky=Electronic>Synthwave; the midnight=Electronic>Synthwave
perturbator=Electronic>Darksynth; carpenter brut=Electronic>Darksynth; gunship=Electronic>Synthwave; kraftwerk=Electronic>Electronica; aphex twin=Electronic>IDM; burial=Electronic>Future Garage
massive attack=Electronic>Trip-Hop; portishead=Electronic>Trip-Hop; the prodigy=Electronic>Big Beat; the chemical brothers=Electronic>Big Beat; justice=House>French House
charlotte de witte=Techno>Peak Time Techno; amelie lens=Techno>Hard Techno; adam beyer=Techno>Driving Techno; carl cox=Techno>Peak Time Techno; boris brejcha=Techno>High-Tech Minimal
armin van buuren=Trance>Uplifting Trance; paul van dyk=Trance>Progressive Trance; tiesto=Trance>Classic Trance; above & beyond=Trance>Uplifting Trance; infected mushroom=Trance>Psytrance
sub zero project=Hardcore & Hard Dance>Rawstyle; headhunterz=Hardcore & Hard Dance>Euphoric Hardstyle; angerfist=Hardcore & Hard Dance>Uptempo Hardcore; da tweekaz=Hardcore & Hard Dance>Hardstyle
pendulum=Drum & Bass>Dancefloor DnB; netsky=Drum & Bass>Liquid Drum & Bass; noisia=Drum & Bass>Neurofunk; sub focus=Drum & Bass>Dancefloor DnB; high contrast=Drum & Bass>Liquid Drum & Bass
skrillex=Dubstep & Bass>Dubstep; excision=Dubstep & Bass>Dubstep; zomboy=Dubstep & Bass>Dubstep; illenium=Dubstep & Bass>Melodic Dubstep; virtual riot=Dubstep & Bass>Dubstep; subtronics=Dubstep & Bass>Riddim
metallica=Metal>Thrash Metal; slayer=Metal>Thrash Metal; megadeth=Metal>Thrash Metal; iron maiden=Metal>Heavy Metal; judas priest=Metal>Heavy Metal; black sabbath=Metal>Doom Metal
slipknot=Metal>Nu Metal; korn=Metal>Nu Metal; linkin park=Metal>Nu Metal; system of a down=Metal>Alternative Metal; rammstein=Industrial & Experimental>Neue Deutsche Harte
nightwish=Metal>Symphonic Metal; sabaton=Metal>Power Metal; amon amarth=Metal>Melodic Death Metal; behemoth=Metal>Black Metal; bring me the horizon=Metal>Metalcore; architects=Metal>Metalcore
parkway drive=Metal>Metalcore; gojira=Metal>Groove Metal; tool=Metal>Progressive Metal; opeth=Metal>Progressive Metal; mayhem=Metal>Black Metal; cannibal corpse=Metal>Brutal Death Metal
green day=Punk>Pop Punk; blink-182=Punk>Pop Punk; sum 41=Punk>Pop Punk; the offspring=Punk>Skate Punk; avril lavigne=Punk>Pop Punk; fall out boy=Punk>Emo Pop; paramore=Punk>Emo Pop
ramones=Punk>Proto-Punk; sex pistols=Punk>Street Punk; the clash=Punk>Punk Rock; bad religion=Punk>Melodic Hardcore; dead kennedys=Punk>Hardcore Punk; machine gun kelly=Punk>Pop Punk
nine inch nails=Industrial & Experimental>Industrial; ministry=Industrial & Experimental>Industrial; marilyn manson=Goth & Dark>Industrial Rock; bauhaus=Goth & Dark>Gothic Rock
the sisters of mercy=Goth & Dark>Gothic Rock; dead can dance=Goth & Dark>Ethereal Wave
johnny cash=Country>Classic Country; dolly parton=Country>Classic Country; willie nelson=Country>Outlaw Country; luke combs=Country>Contemporary Country; morgan wallen=Country>Contemporary Country
chris stapleton=Country>Contemporary Country; zach bryan=Folk & Acoustic>Americana
bob dylan=Folk & Acoustic>Singer-Songwriter; simon & garfunkel=Folk & Acoustic>Folk Revival; mumford & sons=Alternative & Indie>Indie Folk; the lumineers=Alternative & Indie>Indie Folk; damien rice=Folk & Acoustic>Singer-Songwriter
miles davis=Jazz>Cool Jazz; john coltrane=Jazz>Modal Jazz; louis armstrong=Jazz>Dixieland; ella fitzgerald=Jazz>Vocal Jazz; billie holiday=Jazz>Vocal Jazz; dave brubeck=Jazz>Cool Jazz
herbie hancock=Jazz>Jazz Fusion; chet baker=Jazz>Cool Jazz; norah jones=Jazz>Vocal Jazz; frank sinatra=Easy Listening & Oldies>Crooner
b.b. king=Blues>Electric Blues; muddy waters=Blues>Chicago Blues; robert johnson=Blues>Delta Blues; stevie ray vaughan=Blues>Texas Blues; john lee hooker=Blues>Delta Blues
mozart=Classical>Classical Period; beethoven=Classical>Classical Period; bach=Classical>Baroque; vivaldi=Classical>Baroque; chopin=Classical>Romantic; tchaikovsky=Classical>Romantic; debussy=Classical>Impressionism
ludovico einaudi=Classical>Neoclassical; max richter=Classical>Modern Classical; philip glass=Classical>Minimalism; yiruma=Classical>Solo Piano
hans zimmer=Soundtrack & Score>Film Score; john williams=Soundtrack & Score>Film Score; ennio morricone=Soundtrack & Score>Western Score; joe hisaishi=Soundtrack & Score>Studio Ghibli
nobuo uematsu=Soundtrack & Score>Video Game Music; toby fox=Soundtrack & Score>Video Game Music; yuki kajiura=Soundtrack & Score>Anime Soundtrack; c418=Ambient & Chill>Ambient
brian eno=Ambient & Chill>Ambient; tycho=Ambient & Chill>Chillout; jon hopkins=Electronic>Electronica; lofi girl=Lo-fi & Study>Lofi Beats; chillhop music=Lo-fi & Study>Chillhop
the jazz hop cafe=Lo-fi & Study>Jazzhop; idealism=Lo-fi & Study>Lofi Beats; jinsang=Lo-fi & Study>Chillhop
bad bunny=Latin>Reggaeton; daddy yankee=Latin>Reggaeton; j balvin=Latin>Reggaeton; karol g=Latin>Reggaeton; shakira=Pop>Latin Pop; rosalia=Latin>Flamenco; selena=Latin>Tejano
celia cruz=Latin>Salsa; romeo santos=Latin>Bachata; peso pluma=Latin>Corridos Tumbados; anitta=Latin>Brazilian Pop; ozuna=Latin>Latin Trap
bob marley=Reggae & Dancehall>Roots Reggae; peter tosh=Reggae & Dancehall>Roots Reggae; shaggy=Reggae & Dancehall>Reggae Fusion; sean paul=Reggae & Dancehall>Dancehall; vybz kartel=Reggae & Dancehall>Dancehall
burna boy=Afro>Afro-Fusion; wizkid=Afro>Afrobeats; davido=Afro>Afrobeats; tems=Afro>Afro-Soul; fela kuti=Afro>Afrobeat; tyla=Afro>Amapiano; rema=Afro>Afrobeats
bts=Asian Pop>K-Pop; blackpink=Asian Pop>K-Pop; newjeans=Asian Pop>K-Pop; stray kids=Asian Pop>K-Pop; twice=Asian Pop>K-Pop; psy=Asian Pop>K-Pop; yoasobi=Asian Pop>J-Pop; ado=Asian Pop>J-Pop
kenshi yonezu=Asian Pop>J-Pop; mariya takeuchi=Asian Pop>City Pop; tatsuro yamashita=Asian Pop>City Pop; hatsune miku=Asian Pop>Vocaloid; lisa=Asian Pop>Anime Opening; linked horizon=Asian Pop>Anime Opening
arijit singh=Indian & South Asian>Bollywood; a. r. rahman=Indian & South Asian>Bollywood; diljit dosanjh=Indian & South Asian>Punjabi Pop; nusrat fateh ali khan=Indian & South Asian>Qawwali
tarkan=Middle Eastern & North African>Turkish Pop; amr diab=Middle Eastern & North African>Arabic Pop; fairuz=Middle Eastern & North African>Arabic Pop; cheb khaled=Middle Eastern & North African>Rai
okean elzy=Slavic & Eastern European>Ukrainian Rock; okean elzy=Slavic & Eastern European>Ukrainian Rock; vopli vidopliassova=Slavic & Eastern European>Ukrainian Rock; skryabin=Slavic & Eastern European>Ukrainian Rock; antytila=Slavic & Eastern European>Ukrainian Rock
kalush orchestra=Slavic & Eastern European>Ukrainian Hip-Hop; alyona alyona=Slavic & Eastern European>Ukrainian Hip-Hop; jamala=Slavic & Eastern European>Ukrainian Pop; tina karol=Slavic & Eastern European>Ukrainian Pop
monatik=Slavic & Eastern European>Ukrainian Pop; max barskih=Slavic & Eastern European>Ukrainian Pop; potap i nastya=Slavic & Eastern European>Ukrainian Pop; boombox=Slavic & Eastern European>Ukrainian Pop
dakh daughters=Slavic & Eastern European>Ukrainian Ethno; go_a=Slavic & Eastern European>Ukrainian Ethno; onuka=Slavic & Eastern European>Ukrainian Ethno; ziferblat=Slavic & Eastern European>Ukrainian Indie
oxxxymiron=Slavic & Eastern European>Russian Hip-Hop; miyagi=Slavic & Eastern European>Russian Hip-Hop; scriptonite=Slavic & Eastern European>Russian Hip-Hop; morgenshtern=Slavic & Eastern European>Russian Hip-Hop
kino=Slavic & Eastern European>Soviet Rock; viktor tsoi=Slavic & Eastern European>Soviet Rock; ddt=Slavic & Eastern European>Russian Rock; zemfira=Slavic & Eastern European>Russian Rock; splean=Slavic & Eastern European>Russian Rock
mikhail krug=Slavic & Eastern European>Russian Chanson; vladimir vysotsky=Slavic & Eastern European>Bard Music; bulat okudzhava=Slavic & Eastern European>Bard Music; ivan dorn=Slavic & Eastern European>Ukrainian Pop
кино=Slavic & Eastern European>Soviet Rock; океан ельзи=Slavic & Eastern European>Ukrainian Rock; земфира=Slavic & Eastern European>Russian Rock; ддт=Slavic & Eastern European>Russian Rock; скрябін=Slavic & Eastern European>Ukrainian Rock
сплин=Slavic & Eastern European>Russian Rock; віктор цой=Slavic & Eastern European>Soviet Rock; ваня дорн=Slavic & Eastern European>Ukrainian Pop; монатік=Slavic & Eastern European>Ukrainian Pop
edith piaf=European Folk & Traditional>Chanson Francaise; charles aznavour=European Folk & Traditional>Chanson Francaise; amalia rodrigues=European Folk & Traditional>Fado; andrea bocelli=Classical>Opera
helene fischer=European Folk & Traditional>Schlager; eros ramazzotti=European Folk & Traditional>Italian Pop; stromae=Pop>Europop
the stranglers=Alternative & Indie>New Wave; talking heads=Alternative & Indie>New Wave; blondie=Alternative & Indie>New Wave; duran duran=Alternative & Indie>New Wave; the police=Alternative & Indie>New Wave
new order=Alternative & Indie>New Wave; u2=Rock>Arena Rock; r.e.m.=Alternative & Indie>College Rock; pixies=Alternative & Indie>Alternative Rock; sonic youth=Rock>Noise Rock; weezer=Alternative & Indie>Alternative Rock
foo fighters=Alternative & Indie>Alternative Rock; red hot chili peppers=Rock>Funk Rock; muse=Alternative & Indie>Alternative Rock; the white stripes=Rock>Garage Rock; queens of the stone age=Rock>Stoner Rock
kings of leon=Rock>Southern Rock; the black keys=Rock>Blues Rock; royal blood=Rock>Hard Rock; greta van fleet=Rock>Hard Rock; maneskin=Rock>Glam Rock; fleetwood mac=Rock>Soft Rock; eagles=Rock>Soft Rock
the doors=Rock>Psychedelic Rock; jimi hendrix=Rock>Psychedelic Rock; the rolling stones=Rock>Classic Rock; the who=Rock>Classic Rock; deep purple=Rock>Hard Rock; kiss=Rock>Hard Rock; aerosmith=Rock>Hard Rock
bon jovi=Rock>Arena Rock; def leppard=Metal>Glam Metal; scorpions=Rock>Hard Rock; dire straits=Rock>Soft Rock; genesis=Rock>Progressive Rock; yes=Rock>Progressive Rock; rush=Rock>Progressive Rock
the velvet underground=Rock>Art Rock; lou reed=Rock>Art Rock; iggy pop=Punk>Proto-Punk; echo & the bunnymen=Alternative & Indie>Post-Punk; siouxsie and the banshees=Goth & Dark>Gothic Rock
the cranberries=Alternative & Indie>Alternative Rock; evanescence=Metal>Alternative Metal; within temptation=Metal>Symphonic Metal; epica=Metal>Symphonic Metal; lacuna coil=Metal>Gothic Metal
pantera=Metal>Groove Metal; motorhead=Metal>Speed Metal; ozzy osbourne=Metal>Heavy Metal; sepultura=Metal>Thrash Metal; anthrax=Metal>Thrash Metal; in flames=Metal>Melodic Death Metal; emperor=Metal>Black Metal
deafheaven=Metal>Blackgaze; mastodon=Metal>Sludge Metal; babymetal=Asian Pop>Idol Metal; falling in reverse=Metal>Metalcore; bullet for my valentine=Metal>Metalcore; avenged sevenfold=Metal>Heavy Metal
disturbed=Metal>Alternative Metal; breaking benjamin=Alternative & Indie>Post-Grunge; nickelback=Alternative & Indie>Post-Grunge; creed=Alternative & Indie>Post-Grunge; papa roach=Metal>Nu Metal
limp bizkit=Metal>Nu Metal; deftones=Metal>Alternative Metal; rage against the machine=Metal>Rap Metal; shawn mendes=Pop>Teen Pop; selena gomez=Pop>Dance Pop; miley cyrus=Pop>Pop Rock
one direction=Pop>Boy Band; little mix=Pop>Girl Group; maroon 5=Pop>Pop Rock; the chainsmokers=Electronic>Future Bass; sam smith=R&B & Soul>Blue-Eyed Soul; lewis capaldi=Pop>Pop Ballad
james blunt=Pop>Pop Ballad; passenger=Folk & Acoustic>Singer-Songwriter; john legend=R&B & Soul>Contemporary R&B; alicia keys=R&B & Soul>Contemporary R&B; whitney houston=R&B & Soul>Contemporary R&B
mariah carey=R&B & Soul>Contemporary R&B; celine dion=Pop>Pop Ballad; elton john=Rock>Piano Rock; billy joel=Rock>Piano Rock; phil collins=Pop>Soft Pop; sting=Pop>Pop Rock; george michael=Pop>Dance Pop
cher=Pop>Dance Pop; tina turner=Pop>Pop Rock; cyndi lauper=Pop>Synth-pop; tears for fears=Pop>Synth-pop; wham!=Pop>Dance Pop; rick astley=Pop>Dance Pop; modern talking=Pop>Europop
boney m.=Funk & Disco>Disco; roxette=Pop>Pop Rock; ace of base=Pop>Europop; aqua=Pop>Europop; scooter=Electronic>Eurodance; eiffel 65=Electronic>Eurodance; snap!=Electronic>Eurodance
2 unlimited=Electronic>Eurodance; haddaway=Electronic>Eurodance; dr. alban=Electronic>Eurodance; cascada=Electronic>Eurodance; j. cole=Hip-Hop>Conscious Hip-Hop; lil wayne=Hip-Hop>Southern Hip-Hop
nicki minaj=Hip-Hop>Pop Rap; cardi b=Hip-Hop>Trap; megan thee stallion=Hip-Hop>Southern Hip-Hop; lil baby=Hip-Hop>Trap; gunna=Hip-Hop>Trap; young thug=Hip-Hop>Trap; lil nas x=Hip-Hop>Pop Rap
asap rocky=Hip-Hop>Cloud Rap; mac miller=Hip-Hop>Alternative Hip-Hop; ice cube=Hip-Hop>Gangsta Rap; run-dmc=Hip-Hop>Old School Hip-Hop; public enemy=Hip-Hop>Political Hip-Hop
a tribe called quest=Hip-Hop>Jazz Rap; outkast=Hip-Hop>Southern Hip-Hop; nelly=Hip-Hop>Pop Rap; ice spice=Hip-Hop>Drill; lil tecca=Hip-Hop>Melodic Rap; polo g=Hip-Hop>Melodic Rap
lil durk=Hip-Hop>Drill; chief keef=Hip-Hop>Drill; swedish house mafia=House>Progressive House; david guetta=House>Electro House; hardwell=House>Big Room; afrojack=House>Dutch House
kygo=House>Tropical House; lost frequencies=House>Deep House; robin schulz=House>Deep House; zedd=House>Electro House; major lazer=Electronic>Moombahton; jauz=House>Bass House; tchami=House>Future House
oliver heldens=House>Future House; fisher=House>Tech House; chris lake=House>Tech House; john summit=House>Tech House; peggy gou=House>Deep House; jamie xx=Electronic>Electronica
moby=Electronic>Downtempo; air=Electronic>Downtempo; zero 7=Electronic>Downtempo; bonobo=Electronic>Downtempo; royksopp=Electronic>Downtempo; boards of canada=Electronic>Downtempo
vangelis=Soundtrack & Score>Film Score; jean-michel jarre=Electronic>Electronica; tangerine dream=Electronic>Electronica; enya=Ambient & Chill>New Age; sade=R&B & Soul>Quiet Storm
lauryn hill=Hip-Hop>Conscious Hip-Hop; erykah badu=R&B & Soul>Neo-Soul; d'angelo=R&B & Soul>Neo-Soul; sabrina carpenter=Pop>Dance Pop; chappell roan=Pop>Dance Pop
maluma=Latin>Reggaeton; nicky jam=Latin>Reggaeton; luis fonsi=Latin>Latin Ballad; enrique iglesias=Pop>Latin Pop; ricky martin=Pop>Latin Pop; marc anthony=Latin>Salsa; juanes=Latin>Latin Rock
mana=Latin>Latin Rock; carlos vives=Latin>Vallenato; juan gabriel=Latin>Ranchera; vicente fernandez=Latin>Ranchera; los tigres del norte=Latin>Norteno
exo=Asian Pop>K-Pop; seventeen=Asian Pop>K-Pop; aespa=Asian Pop>K-Pop; ive=Asian Pop>K-Pop; le sserafim=Asian Pop>K-Pop; itzy=Asian Pop>K-Pop; red velvet=Asian Pop>K-Pop; bigbang=Asian Pop>K-Pop
g-dragon=Asian Pop>K-Pop; iu=Asian Pop>K-Pop; jay chou=Asian Pop>C-Pop; teresa teng=Asian Pop>C-Pop; x japan=Asian Pop>J-Rock; one ok rock=Asian Pop>J-Rock; radwimps=Asian Pop>J-Rock
official hige dandism=Asian Pop>J-Pop; king gnu=Asian Pop>J-Pop; eve=Asian Pop>J-Pop; zutomayo=Asian Pop>J-Pop; nautilus pompilius=Slavic & Eastern European>Soviet Rock; akvarium=Slavic & Eastern European>Soviet Rock
alisa=Slavic & Eastern European>Russian Rock; mumiy troll=Slavic & Eastern European>Russian Rock; lumen=Slavic & Eastern European>Russian Rock; bi-2=Slavic & Eastern European>Russian Rock
t-fest=Slavic & Eastern European>Russian Hip-Hop; face=Slavic & Eastern European>Russian Hip-Hop; husky=Slavic & Eastern European>Russian Hip-Hop; basta=Slavic & Eastern European>Russian Hip-Hop
noize mc=Slavic & Eastern European>Russian Hip-Hop; egor kreed=Slavic & Eastern European>Russian Pop; ani lorak=Slavic & Eastern European>Ukrainian Pop; loboda=Slavic & Eastern European>Ukrainian Pop
verka serduchka=Slavic & Eastern European>Ukrainian Pop; kazka=Slavic & Eastern European>Ukrainian Pop; the hardkiss=Slavic & Eastern European>Ukrainian Rock; vivienne mort=Slavic & Eastern European>Ukrainian Indie
dzidzio=Slavic & Eastern European>Ukrainian Pop; nadia dorofeeva=Slavic & Eastern European>Ukrainian Pop; artem pivovarov=Slavic & Eastern European>Ukrainian Pop; tvorchi=Slavic & Eastern European>Ukrainian Pop
jerry heil=Slavic & Eastern European>Ukrainian Pop; druha rika=Slavic & Eastern European>Ukrainian Rock; tik=Slavic & Eastern European>Ukrainian Rock; kozak system=Slavic & Eastern European>Ukrainian Hip-Hop
mad heads=Slavic & Eastern European>Ukrainian Punk
"""

# ----------------------------------------------------------------------------------------------------------------------


def _norm(s):
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9Ѐ-ӿ぀-ヿ一-鿿]+", " ", s)
    return " " + s.strip() + " "


def _load():
    genres, seen = [], set()
    for line in DATA.strip().splitlines():
        if ":" not in line:
            continue
        g, subs = line.split(":", 1)
        out = []
        for s in subs.split(","):
            s = s.strip()
            if s and s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
        genres.append((g.strip(), out))
    return genres


GENRES = _load()
GENRE_NAMES = [g for g, _ in GENRES]
SUB_COUNT = sum(len(s) for _, s in GENRES)
SUB_GENRE = {s.lower(): g for g, subs in GENRES for s in subs}


def catalog():
    return [{"g": g, "subs": subs} for g, subs in GENRES]


def _variants(name, extra=()):
    v = {_norm(name).strip()}
    v.update(_norm(x).strip() for x in extra)
    v.discard("")
    return [x for x in v]


def _build():
    entries = []   # (genre, sub or None, variants, weight)
    for g, subs in GENRES:
        entries.append((g, None, _variants(g, GENRE_ALIASES.get(g, ())), 0.6))
        for s in subs:
            w = 0.5 if s.lower() in GENERIC else 1.0
            entries.append((g, s, _variants(s, SUB_ALIASES.get(s, ())), w))
    return entries


ENTRIES = _build()


def _load_artists():
    out = {}
    for chunk in ARTISTS.replace("\n", ";").split(";"):
        chunk = chunk.strip()
        if "=" not in chunk:
            continue
        a, gs = chunk.rsplit("=", 1)
        if ">" not in gs:
            continue
        g, s = [x.strip() for x in gs.split(">", 1)]
        if g in GENRE_NAMES and s.lower() in SUB_GENRE and SUB_GENRE[s.lower()] == g:
            out.setdefault(a.strip().lower(), (g, next(x for x in dict(GENRES)[g] if x.lower() == s.lower())))
    return out


ARTIST_MAP = _load_artists()


_INDEX = None


def _index():
    global _INDEX
    if _INDEX is None:
        _INDEX = []
        for g, subs in GENRES:
            _INDEX.append((g, None, [_norm(g).strip()] + [_norm(a).strip() for a in GENRE_ALIASES.get(g, ())], ""))
            for s in subs:
                _INDEX.append((g, s, [_norm(s).strip()] + [_norm(a).strip() for a in SUB_ALIASES.get(s, ())], _norm(g).strip()))
    return _INDEX


def search(q, limit=60):
    """Genres and subgenres for what was typed: exact name, name start, every typed word at the start of a word, any order; aliases count
    (rap, dnb, kpop...). A typo falls back to the closest names. Best matches first, genres before subgenres."""
    qn = _norm(q).strip()
    if not qn:
        return []
    toks = qn.split()
    found = {}
    for g, sub, names, gname in _index():
        best = None
        for nm in names:
            if nm == qn:
                r = 0
            elif nm.startswith(qn):
                r = 1
            elif all(f" {t}" in f" {nm}" for t in toks):
                r = 2
            elif len(qn) >= 3 and qn in nm:
                r = 3
            else:
                continue
            best = r if best is None else min(best, r)
        if best is None and gname and all(f" {t}" in f" {names[0]} {gname}" for t in toks):
            best = 4
        if best is not None:
            found[(g, sub)] = (best, 0 if sub is None else 1, len(names[0]))
    if not found and len(qn) >= 3:
        import difflib
        pool = {}
        for g, sub, names, _ in _index():
            pool[names[0]] = (g, sub)
        for m in difflib.get_close_matches(qn, list(pool), n=8, cutoff=0.6):
            found[pool[m]] = (5, 0 if pool[m][1] is None else 1, len(m))
    ranked = sorted(found.items(), key=lambda kv: kv[1])
    return [{"g": g, "sub": sub} for (g, sub), _ in ranked[:limit]]


def _hit(text, variants):
    return any(f" {v} " in text for v in variants)


# the genre names of other services (iTunes and so on) -> our genres
LABELS = {
    "pop": ("Pop", None), "k-pop": ("Asian Pop", "K-Pop"), "j-pop": ("Asian Pop", "J-Pop"), "c-pop": ("Asian Pop", "C-Pop"), "mandopop": ("Asian Pop", "Mandopop"),
    "cantopop": ("Asian Pop", "Cantopop"), "hip-hop/rap": ("Hip-Hop", None), "hip hop/rap": ("Hip-Hop", None), "rap": ("Hip-Hop", None), "hip-hop": ("Hip-Hop", None),
    "r&b/soul": ("R&B & Soul", None), "r&b": ("R&B & Soul", "Contemporary R&B"), "soul": ("R&B & Soul", "Classic Soul"), "rock": ("Rock", None), "hard rock": ("Rock", "Hard Rock"),
    "alternative": ("Alternative & Indie", "Alternative Rock"), "indie rock": ("Alternative & Indie", "Indie Rock"), "indie pop": ("Pop", "Indie Pop"), "punk": ("Punk", None),
    "metal": ("Metal", None), "heavy metal": ("Metal", "Heavy Metal"), "dance": ("Electronic", None), "electronic": ("Electronic", None), "house": ("House", None),
    "techno": ("Techno", None), "trance": ("Trance", None), "dubstep": ("Dubstep & Bass", "Dubstep"), "ambient": ("Ambient & Chill", "Ambient"), "new age": ("Ambient & Chill", "New Age"),
    "downtempo": ("Electronic", "Downtempo"), "trip-hop": ("Electronic", "Trip-Hop"), "country": ("Country", None), "folk": ("Folk & Acoustic", "Folk"),
    "singer/songwriter": ("Folk & Acoustic", "Singer-Songwriter"), "americana": ("Folk & Acoustic", "Americana"), "bluegrass": ("Folk & Acoustic", "Bluegrass"),
    "jazz": ("Jazz", None), "blues": ("Blues", None), "classical": ("Classical", None), "opera": ("Classical", "Opera"), "soundtrack": ("Soundtrack & Score", None),
    "latin": ("Latin", None), "reggaeton": ("Latin", "Reggaeton"), "urbano latino": ("Latin", "Latin Urban"), "salsa y tropical": ("Latin", "Salsa"),
    "musica mexicana": ("Latin", "Regional Mexican"), "mexicana": ("Latin", "Regional Mexican"), "reggae": ("Reggae & Dancehall", None), "dancehall": ("Reggae & Dancehall", "Dancehall"),
    "afrobeats": ("Afro", "Afrobeats"), "african": ("Afro", None), "worldwide": ("World & Traditional", None), "world": ("World & Traditional", None),
    "bollywood": ("Indian & South Asian", "Bollywood"), "indian": ("Indian & South Asian", None), "christian & gospel": ("Gospel & Christian", None), "gospel": ("Gospel & Christian", "Gospel"),
    "children's music": ("Kids & Family", None), "kids": ("Kids & Family", None), "holiday": ("Moods & Occasions", "Christmas"), "christmas": ("Moods & Occasions", "Christmas"),
    "comedy": ("Comedy & Novelty", None), "easy listening": ("Easy Listening & Oldies", "Easy Listening"), "oldies": ("Easy Listening & Oldies", "Oldies"),
    "anime": ("Asian Pop", "Anime Opening"), "russian pop": ("Slavic & Eastern European", "Russian Pop"), "russian rock": ("Slavic & Eastern European", "Russian Rock"),
    "russian rap": ("Slavic & Eastern European", "Russian Hip-Hop"), "russian hip-hop": ("Slavic & Eastern European", "Russian Hip-Hop"), "ukrainian pop": ("Slavic & Eastern European", "Ukrainian Pop"),
    "ukrainian rock": ("Slavic & Eastern European", "Ukrainian Rock"), "ukrainian": ("Slavic & Eastern European", None), "russian": ("Slavic & Eastern European", None),
    "chanson francaise": ("European Folk & Traditional", "Chanson Francaise"), "french pop": ("European Folk & Traditional", "French Pop"), "german pop": ("European Folk & Traditional", "German Pop"),
    "schlager": ("European Folk & Traditional", "Schlager"), "arabic": ("Middle Eastern & North African", None), "turkish": ("Middle Eastern & North African", "Turkish Pop"),
    "j-rock": ("Asian Pop", "J-Rock"), "k-rock": ("Asian Pop", "K-Rock"), "disco": ("Funk & Disco", "Disco"), "funk": ("Funk & Disco", "Funk"), "lounge": ("Ambient & Chill", "Lounge"),
    "chill-out": ("Ambient & Chill", "Chillout"), "lo-fi": ("Lo-fi & Study", "Lofi Beats"), "phonk": ("Phonk & Drift", "Phonk"), "grunge": ("Alternative & Indie", "Grunge"),
    "emo": ("Alternative & Indie", "Emo"), "ska": ("Reggae & Dancehall", "Ska"), "swing": ("Jazz", "Swing"), "big band": ("Jazz", "Big Band"), "vocal": ("Jazz", "Vocal Jazz"),
}


def from_label(label):
    """A genre name from another service -> (genre, subgenre or None), or None."""
    n = _norm(label).strip()
    raw = (label or "").strip().lower()
    for k in (raw, n):
        if k in LABELS:
            return LABELS[k]
    if n in SUB_GENRE_NORM:
        return SUB_GENRE_NORM[n]
    for g in GENRE_NAMES:
        if _norm(g).strip() == n:
            return (g, None)
    for g, al in GENRE_ALIASES.items():
        if n in [_norm(x).strip() for x in al]:
            return (g, None)
    return None


SUB_GENRE_NORM = {_norm(s).strip(): (g, s) for g, subs in GENRES for s in subs}

# words that tell something about the genre although they are not a genre name: (word, genre, subgenre, weight)
WORDS = [
    ("type beat", "Instrumental & Beats", "Type Beat", 3.0), ("instrumental", "Instrumental & Beats", None, 1.5), ("karaoke", "Dance & Party", "Karaoke Hits", 1.5),
    ("acoustic", "Folk & Acoustic", "Acoustic Pop", 1.2), ("remix", "Dance & Party", "Remix", 1.0), ("bootleg", "Dance & Party", "Bootleg", 1.5),
    ("orchestral", "Classical", "Orchestral", 1.5), ("symphony", "Classical", "Symphony", 2.0), ("op ", "Asian Pop", "Anime Opening", 0.8),
    ("ost", "Soundtrack & Score", None, 1.5), ("lullaby", "Kids & Family", "Lullabies", 2.0), ("nursery", "Kids & Family", "Nursery Rhymes", 2.0),
    ("8d audio", "Dance & Party", None, 0.5), ("nightcore", "Electronic", "Nightcore", 3.0), ("vip mix", "Dubstep & Bass", None, 1.0),
    ("hardstyle", "Hardcore & Hard Dance", "Hardstyle", 3.0), ("riddim", "Dubstep & Bass", "Riddim", 3.0), ("liquid", "Drum & Bass", "Liquid Drum & Bass", 1.0),
    ("bassline", "Electronic", "Bassline", 1.0), ("unplugged", "Folk & Acoustic", "Unplugged", 2.0), ("feat. rapper", "Hip-Hop", None, 1.0),
    ("freestyle", "Hip-Hop", "Freestyle Rap", 1.5), ("cypher", "Hip-Hop", "Cypher", 2.5), ("prod. by", "Hip-Hop", None, 1.0), ("prod by", "Hip-Hop", None, 1.0),
    ("тримай", "Slavic & Eastern European", None, 0.5),
]


def _scripts(text):
    """Writing systems in the text -> boosts."""
    out = []
    if re.search(r"[가-힯]", text):
        out.append(("Asian Pop", "K-Pop", 4.0))
    if re.search(r"[぀-ヿ]", text):
        out.append(("Asian Pop", "J-Pop", 4.0))
    elif re.search(r"[一-鿿]", text):
        out.append(("Asian Pop", "C-Pop", 3.0))
    if re.search(r"[؀-ۿ]", text):
        out.append(("Middle Eastern & North African", None, 3.0))
    if re.search(r"[֐-׿]", text):
        out.append(("Middle Eastern & North African", "Israeli Pop", 3.0))
    if re.search(r"[ऀ-ൿ]", text):
        out.append(("Indian & South Asian", None, 3.0))
    if re.search(r"[฀-๿]", text):
        out.append(("Asian Pop", "Thai Pop", 3.0))
    if re.search(r"[Ͱ-Ͽ]", text):
        out.append(("European Folk & Traditional", "Greek Laiko", 2.0))
    if re.search(r"[іїєґІЇЄҐ]", text):
        out.append(("Slavic & Eastern European", "Ukrainian Pop", 2.5))
    elif re.search(r"[Ѐ-ӿ]", text):
        out.append(("Slavic & Eastern European", None, 2.0))
    return out


def predict(title="", channel="", tags=(), desc="", artist="", prior=None, extra="", hints=None):
    """Guess the genre. Returns {"top": {"g","sub","conf"} or None, "alts": [...]}.
    prior = {genre_name: weight} (a weak hint); extra = more text (for example the names of your playlists with the song);
    hints = [(genre, subgenre or None, weight)] from outside (another service, what was learned about the author)."""
    t_title, t_chan = _norm(title), _norm(channel)
    t_tags = _norm(" , ".join(str(x) for x in (tags or [])[:40]))
    t_desc = _norm((desc or "")[:900])
    t_extra = _norm(extra or "")
    score = {}   # (g, sub) -> value
    for g, sub, variants, w in ENTRIES:
        v = 0.0
        if _hit(t_tags, variants):
            v += 3.0
        if _hit(t_title, variants):
            v += 2.5
        if _hit(t_chan, variants):
            v += 1.5
        if _hit(t_desc, variants):
            v += 1.2
        if t_extra.strip() and _hit(t_extra, variants):
            v += 3.5
        if v:
            words = max(len(x.split()) for x in variants)
            v *= w * (1 + 0.35 * (words - 1))
            score[(g, sub)] = score.get((g, sub), 0) + v
    a = (artist or "").strip().lower()
    for name in {a, _norm(channel).strip().replace(" topic", ""), _norm(title.split(" - ")[0]).strip()}:
        hit = ARTIST_MAP.get(name)
        if hit:
            score[(hit[0], hit[1])] = score.get((hit[0], hit[1]), 0) + 12
            break
    for g, wgt in (prior or {}).items():
        if g in GENRE_NAMES:
            score[(g, None)] = score.get((g, None), 0) + wgt
    blob = f" {title} {channel} {' '.join(str(x) for x in (tags or [])[:30])} ".lower()
    nb = _norm(blob)
    for word, g, sub, w in WORDS:
        if f" {word.strip()} " in nb:
            score[(g, sub)] = score.get((g, sub), 0) + w
    for g, sub, w in _scripts(f"{title} {channel}"):
        score[(g, sub)] = score.get((g, sub), 0) + w
    for g, sub, w in (hints or []):
        if g in GENRE_NAMES:
            if sub and SUB_GENRE.get(sub.lower()) != g:
                sub = None
            score[(g, sub)] = score.get((g, sub), 0) + w
    if not score:
        return {"top": None, "alts": []}
    tot = {}
    for (g, sub), v in score.items():
        tot[g] = tot.get(g, 0) + v * (1 if sub else 0.8)
    best_g = max(tot, key=tot.get)
    subs = {s: v for (g, s), v in score.items() if g == best_g and s}
    best_s = max(subs, key=subs.get) if subs else None
    conf = min(1.0, tot[best_g] / 8.0)
    alts = [{"g": g, "score": round(v, 2)} for g, v in sorted(tot.items(), key=lambda x: -x[1])[1:4]]
    return {"top": {"g": best_g, "sub": best_s, "conf": round(conf, 2)}, "alts": alts}
