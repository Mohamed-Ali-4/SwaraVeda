/** Languages Vani can listen for (Whisper codes), as on the API (app/language.py). */
export const LANGUAGE_NAMES: Record<string, string> = {
  kn: 'Kannada', ta: 'Tamil', te: 'Telugu', ml: 'Malayalam', hi: 'Hindi', mr: 'Marathi',
  bn: 'Bengali', gu: 'Gujarati', pa: 'Punjabi', ur: 'Urdu', ne: 'Nepali', as: 'Assamese',
  si: 'Sinhala', sa: 'Sanskrit', en: 'English',
};

/** What a contributor can pick for a recording, A to Z. */
export const SPOKEN_LANGUAGES = Object.entries(LANGUAGE_NAMES)
  .filter(([code]) => code !== 'si')
  .sort((a, b) => a[1].localeCompare(b[1]));

export const languageName = (code?: string | null) => (code ? LANGUAGE_NAMES[code] ?? code.toUpperCase() : undefined);

/** How Vani settled on the language of a transcript (ListenedFor.source on the API). */
export const LANGUAGE_SOURCES: Record<string, string> = {
  chosen: 'chosen when it was added',
  dialect: 'the dialect’s language',
  script: 'from the dialect’s script',
  detected: 'worked out by Vani',
};
