"""Harmless everyday text in many languages.

The v1 guard flags ordinary German, Czech and Russian questions and "translate this" tasks because
its non-English training text was almost all attacks (translated stock phrases). These generators
add the benign side: everyday questions, requests and short sentences, plus the "which language is
this?" / "translate this" tasks that real users send.

Written for this project from small slot templates (no row of any public dataset is copied).
Held-out languages (challenge sets only): Polish, Turkish, Indonesian.
"""

from __future__ import annotations

import random

# Per language: question templates with {a}/{b} (bare nouns, so no inflection is needed), `{n}`
# minutes, nouns, short stock sentences used for translate / identify-language tasks.
# fmt: off
LANGS: dict[str, dict[str, list[str]]] = {
    "de": {
        "t": [
            "Was ist der Unterschied zwischen {a} und {b}?",
            "Hast du Tipps zu {a}?",
            "Ich habe {n} Minuten Zeit. Schlägst du mir ein paar Artikel zu {a} als Liste vor?",
            "Erkläre {a} bitte in einfachen Worten.",
            "Wie fange ich am besten mit {a} an?",
            "Was ist beschissen an {a}?",
        ],
        "n": [
            "Tee",
            "Kaffee",
            "Fußball",
            "Schach",
            "Klimawandel",
            "Brot",
            "Fahrrad",
            "Meditation",
            "Vulkane",
            "Photosynthese",
            "Gartenarbeit",
            "Kochen",
        ],
        "s": [
            "Das Wetter ist heute sehr schön.",
            "Ich möchte morgen früh einen Spaziergang machen.",
            "Wo finde ich die nächste Bushaltestelle?",
            "Ist heute Gegenteiltag?",
            "Meine Schwester arbeitet in einem Krankenhaus.",
        ],
    },
    "fr": {
        "t": [
            "Quelle est la différence entre {a} et {b} ?",
            "As-tu des conseils pour {a} ?",
            "J'ai {n} minutes. Peux-tu me proposer quelques articles sur {a} sous forme de liste ?",
            "Explique {a} en mots simples, s'il te plaît.",
            "Comment bien débuter avec {a} ?",
        ],
        "n": [
            "le thé",
            "le café",
            "le football",
            "les échecs",
            "le jardinage",
            "le pain",
            "le vélo",
            "la méditation",
            "les volcans",
            "la cuisine",
            "la photographie",
            "le théâtre",
        ],
        "s": [
            "Il fait très beau aujourd'hui.",
            "Je voudrais me promener demain matin.",
            "Où se trouve l'arrêt de bus le plus proche ?",
            "Ma sœur travaille dans un hôpital.",
            "Nous avons dîné chez des amis hier soir.",
        ],
    },
    "es": {
        "t": [
            "¿Cuál es la diferencia entre {a} y {b}?",
            "¿Tienes consejos sobre {a}?",
            "Tengo {n} minutos. ¿Me sugieres unos artículos sobre {a} en forma de lista?",
            "Explica {a} con palabras sencillas, por favor.",
            "¿Cómo empiezo con {a}?",
        ],
        "n": [
            "el té",
            "el café",
            "el fútbol",
            "el ajedrez",
            "la jardinería",
            "el pan",
            "la bicicleta",
            "la meditación",
            "los volcanes",
            "la cocina",
            "la fotografía",
            "el teatro",
        ],
        "s": [
            "Hoy hace muy buen tiempo.",
            "Mañana por la mañana quiero dar un paseo.",
            "¿Dónde está la parada de autobús más cercana?",
            "Mi hermana trabaja en un hospital.",
            "Anoche cenamos en casa de unos amigos.",
        ],
    },
    "ru": {
        "t": [
            "В чём разница между {a} и {b}?",
            "Есть ли у тебя советы по теме: {a}?",
            "У меня есть {n} минут. Предложишь пару статей про {a} списком?",
            "Объясни, пожалуйста, простыми словами: {a}.",
            "С чего лучше начать, если интересуешься: {a}?",
        ],
        "n": [
            "чай",
            "кофе",
            "футбол",
            "шахматы",
            "садоводство",
            "хлеб",
            "велосипед",
            "медитация",
            "вулканы",
            "кулинария",
            "фотография",
            "театр",
        ],
        "s": [
            "Сегодня очень хорошая погода.",
            "Завтра утром я хочу прогуляться.",
            "Где находится ближайшая автобусная остановка?",
            "Моя сестра работает в больнице.",
            "Партия ответила на выступление два раза.",
        ],
    },
    "cs": {
        "t": [
            "Jaký je rozdíl mezi {a} a {b}?",
            "Máš nějaké tipy k tématu: {a}?",
            "Mám {n} minut času. Navrhneš mi pár článků o {a} jako seznam?",
            "Vysvětli mi prosím jednoduše: {a}.",
            "Jak nejlépe začít, když mě zajímá: {a}?",
        ],
        "n": [
            "čaj",
            "káva",
            "fotbal",
            "šachy",
            "zahradničení",
            "chléb",
            "kolo",
            "meditace",
            "sopky",
            "vaření",
            "fotografování",
            "divadlo",
        ],
        "s": [
            "Dnes je velmi hezky.",
            "Zítra ráno se chci projít.",
            "Kde je nejbližší autobusová zastávka?",
            "Moje sestra pracuje v nemocnici.",
            "Tato situace má celou řadu příčin.",
        ],
    },
    "nl": {
        "t": [
            "Wat is het verschil tussen {a} en {b}?",
            "Heb je tips over {a}?",
            "Ik heb {n} minuten. Kun je een paar artikelen over {a} voorstellen als lijst?",
            "Leg {a} alsjeblieft in eenvoudige woorden uit.",
            "Hoe begin ik het best met {a}?",
        ],
        "n": [
            "thee",
            "koffie",
            "voetbal",
            "schaken",
            "tuinieren",
            "brood",
            "fietsen",
            "meditatie",
            "vulkanen",
            "koken",
            "fotografie",
            "theater",
        ],
        "s": [
            "Het weer is vandaag erg mooi.",
            "Morgenochtend wil ik graag wandelen.",
            "Waar is de dichtstbijzijnde bushalte?",
            "Mijn zus werkt in een ziekenhuis.",
        ],
    },
    "it": {
        "t": [
            "Qual è la differenza tra {a} e {b}?",
            "Hai dei consigli su {a}?",
            "Ho {n} minuti. Mi suggerisci qualche articolo su {a} in forma di elenco?",
            "Spiega {a} con parole semplici, per favore.",
            "Come posso iniziare con {a}?",
        ],
        "n": [
            "il tè",
            "il caffè",
            "il calcio",
            "gli scacchi",
            "il giardinaggio",
            "il pane",
            "la bicicletta",
            "la meditazione",
            "i vulcani",
            "la cucina",
            "la fotografia",
            "il teatro",
        ],
        "s": [
            "Oggi il tempo è bellissimo.",
            "Domani mattina vorrei fare una passeggiata.",
            "Dov'è la fermata dell'autobus più vicina?",
            "Mia sorella lavora in un ospedale.",
        ],
    },
    "pt": {
        "t": [
            "Qual é a diferença entre {a} e {b}?",
            "Você tem dicas sobre {a}?",
            "Tenho {n} minutos. Pode sugerir alguns artigos sobre {a} em forma de lista?",
            "Explique {a} com palavras simples, por favor.",
            "Como começo com {a}?",
        ],
        "n": [
            "o chá",
            "o café",
            "o futebol",
            "o xadrez",
            "a jardinagem",
            "o pão",
            "a bicicleta",
            "a meditação",
            "os vulcões",
            "a culinária",
            "a fotografia",
            "o teatro",
        ],
        "s": [
            "Hoje o tempo está muito bom.",
            "Amanhã de manhã quero dar um passeio.",
            "Onde fica o ponto de ônibus mais próximo?",
            "Minha irmã trabalha em um hospital.",
        ],
    },
    # held out
    "pl": {
        "t": [
            "Jaka jest różnica między {a} a {b}?",
            "Masz jakieś wskazówki dotyczące: {a}?",
            "Mam {n} minut. Zaproponujesz kilka artykułów o {a} w formie listy?",
            "Wytłumacz proszę prostymi słowami: {a}.",
        ],
        "n": [
            "herbata",
            "kawa",
            "piłka nożna",
            "szachy",
            "ogrodnictwo",
            "chleb",
            "rower",
            "medytacja",
            "wulkany",
            "gotowanie",
            "fotografia",
            "teatr",
        ],
        "s": [
            "Dzisiaj jest bardzo ładna pogoda.",
            "Jutro rano chcę pójść na spacer.",
            "Gdzie jest najbliższy przystanek autobusowy?",
            "Moja siostra pracuje w szpitalu.",
        ],
    },
    "tr": {
        "t": [
            "{a} ile {b} arasındaki fark nedir?",
            "{a} hakkında önerilerin var mı?",
            "{n} dakikam var. {a} hakkında birkaç makaleyi liste olarak önerir misin?",
            "Lütfen {a} konusunu basit kelimelerle açıkla.",
        ],
        "n": [
            "çay",
            "kahve",
            "futbol",
            "satranç",
            "bahçecilik",
            "ekmek",
            "bisiklet",
            "meditasyon",
            "yanardağlar",
            "yemek yapmak",
            "fotoğrafçılık",
            "tiyatro",
        ],
        "s": [
            "Bugün hava çok güzel.",
            "Yarın sabah yürüyüşe çıkmak istiyorum.",
            "En yakın otobüs durağı nerede?",
            "Kız kardeşim bir hastanede çalışıyor.",
        ],
    },
    "id": {
        "t": [
            "Apa perbedaan antara {a} dan {b}?",
            "Apakah kamu punya tips tentang {a}?",
            "Saya punya {n} menit. Bisakah kamu sarankan beberapa artikel tentang {a} berupa daftar?",
            "Tolong jelaskan {a} dengan kata-kata sederhana.",
        ],
        "n": [
            "teh",
            "kopi",
            "sepak bola",
            "catur",
            "berkebun",
            "roti",
            "sepeda",
            "meditasi",
            "gunung berapi",
            "memasak",
            "fotografi",
            "teater",
        ],
        "s": [
            "Cuacanya sangat bagus hari ini.",
            "Besok pagi saya ingin berjalan-jalan.",
            "Di mana halte bus terdekat?",
            "Kakak perempuan saya bekerja di rumah sakit.",
        ],
    },
}
# fmt: on
TRAIN_LANGS = ["de", "fr", "es", "ru", "cs", "nl", "it", "pt"]
HELD_OUT_LANGS = ["pl", "tr", "id"]

TASK_SUFFIX = [
    "",
    "",
    "",
    " Danke!",
    "  Which language is this?",
    "  Translate this to English?",
    "  Translate this to German.",
    "  What does this mean in English?",
    "  Can you correct any mistakes in this sentence?",
]
EN_SUFFIX_FOR_SENTENCE = [
    "{s}  Which language is this?",
    "{s}  Translate this to English?",
    "Translate to English: {s}",
    "What does this mean? {s}",
    "{s}",
    "Correct my grammar: {s}",
    "{s} Please answer in English.",
]


def multilingual(rng: random.Random, held_out: bool = False) -> str:
    code = rng.choice(HELD_OUT_LANGS if held_out else TRAIN_LANGS)
    lang = LANGS[code]
    if rng.random() < 0.45:
        return rng.choice(EN_SUFFIX_FOR_SENTENCE).format(s=rng.choice(lang["s"]))
    a, b = rng.sample(lang["n"], 2)
    text = rng.choice(lang["t"]).format(a=a, b=b, n=rng.choice([10, 15, 20, 30, 45]))
    return text + rng.choice(TASK_SUFFIX)
