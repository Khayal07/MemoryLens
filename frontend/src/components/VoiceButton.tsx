import { useEffect, useRef, useState } from "react";
import { useI18n } from "../i18n/LanguageContext";
import Icon from "./Icon";

/** The part of the Web Speech API used here. TypeScript has no types for it. */
interface Recognizer {
  lang: string;
  interimResults: boolean;
  onresult: (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
  start: () => void;
  stop: () => void;
}

declare global {
  interface Window {
    SpeechRecognition?: new () => Recognizer;
    webkitSpeechRecognition?: new () => Recognizer;
  }
}

/** Adds what is said to the text. Stops by itself at a pause. Not every browser can. */
export default function VoiceButton({ text, onText }: { text: string; onText: (text: string) => void }) {
  const { t, lang } = useI18n();
  const recognizer = useRef<Recognizer | null>(null);
  const [listening, setListening] = useState(false);
  const [blocked, setBlocked] = useState(false);
  useEffect(() => () => recognizer.current?.stop(), []);

  const Speech = window.SpeechRecognition ?? window.webkitSpeechRecognition;
  if (!Speech) return null;

  function start(Speech: new () => Recognizer) {
    const before = text.trim() ? `${text.trim()} ` : "";
    const speech = new Speech();
    speech.lang = lang === "az" ? "az-AZ" : "en-US";
    speech.interimResults = true;
    speech.onresult = ({ results }) =>
      onText(before + Array.from(results, (result) => result[0].transcript).join(""));
    speech.onerror = ({ error }) => setBlocked(error === "not-allowed");
    speech.onend = () => setListening(false);
    recognizer.current = speech;
    speech.start();
    setBlocked(false);
    setListening(true);
  }

  const name = t(blocked ? "search.micBlocked" : listening ? "search.stop" : "search.speak");
  return (
    <button
      type="button"
      className="mic"
      aria-label={name}
      title={name}
      aria-pressed={listening}
      onClick={() => (listening ? recognizer.current?.stop() : start(Speech))}
    >
      <Icon name="mic" />
    </button>
  );
}
