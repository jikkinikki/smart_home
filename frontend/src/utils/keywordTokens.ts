// Turns a typed phrase into the tokens the keyword spotting model understands,
// e.g. "hey jarvis" -> "▁HE Y ▁JA R VI S".
//
// The model's vocabulary (bpe.vocab: "piece<tab>score" per line) comes from a SentencePiece
// unigram model, so each word is split into the pieces with the highest total score.

const WORD_START = '▁';

export type KeywordVocabulary = Map<string, number>;

export async function loadKeywordVocabulary(url: string): Promise<KeywordVocabulary> {

    const response = await fetch(url);

    if (!response.ok)
        throw new Error(`Couldn't load the keyword vocabulary (${response.status})`);

    const lines = (await response.text()).trim().split(/\r?\n/);

    return new Map(lines.map(line => {

        const [piece = '', score = '0'] = line.split('\t');
        return [piece, Number(score)];
    }));
}

// "  Hey   Jarvis " -> "hey jarvis"
export function toCleanPhrase(phrase: string) {

    return phrase.trim().toLowerCase().split(/\s+/).join(' ');
}

// undefined when a word can't be built from the vocabulary (e.g. it has digits or symbols)
export function toKeywordTokens(phrase: string, vocabulary: KeywordVocabulary): string[] | undefined {

    const words = phrase.toUpperCase().trim().split(/\s+/).filter(Boolean);
    const tokens: string[] = [];

    for (const word of words) {

        const pieces = splitWord(WORD_START + word, vocabulary);

        if (!pieces)
            return undefined;

        tokens.push(...pieces);
    }

    return tokens.length > 0 ? tokens : undefined;
}

// The best scoring split of the word into vocabulary pieces
function splitWord(word: string, vocabulary: KeywordVocabulary): string[] | undefined {

    const characters = [...word];

    // bestSplits[end] = the best split of the first `end` characters: its score and where its last piece starts
    const bestSplits = [{ score: 0, lastPieceStart: 0 }];

    for (let end = 1; end <= characters.length; end++) {

        bestSplits[end] = { score: -Infinity, lastPieceStart: -1 };

        for (let start = 0; start < end; start++) {

            const pieceScore = vocabulary.get(characters.slice(start, end).join(''));
            const scoreBefore = bestSplits[start]!.score;

            if (pieceScore === undefined || scoreBefore === -Infinity)
                continue;

            if (scoreBefore + pieceScore > bestSplits[end]!.score)
                bestSplits[end] = { score: scoreBefore + pieceScore, lastPieceStart: start };
        }
    }

    if (bestSplits[characters.length]!.score === -Infinity)
        return undefined;

    const pieces: string[] = [];

    for (let end = characters.length; end > 0; end = bestSplits[end]!.lastPieceStart)
        pieces.unshift(characters.slice(bestSplits[end]!.lastPieceStart, end).join(''));

    return pieces;
}
