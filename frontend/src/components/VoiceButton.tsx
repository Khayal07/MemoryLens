import { useEffect, useRef, useState } from "react";
import type { Key } from "../i18n/en";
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

interface Props {
  text: string;
  onText: (text: string) => void;
  onProblem: (problem: Key | null) => void;
}

/** Adds what is said to the text. Stops by itself at a pause. Not every browser can. */
export default function VoiceButton({ text, onText, onProblem }: Props) {
  const { t, lang } = useI18n();
  const recognizer = useRef<Recognizer | null>(null);
  const [listening, setListening] = useState(false);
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
    speech.onerror = ({ error }) => {
      if (error === "aborted") return;
      const blocked = error === "not-allowed" || error === "service-not-allowed";
      onProblem(blocked ? "search.micBlocked" : "search.micFailed");
    };
    speech.onend = () => setListening(false);
    recognizer.current = speech;
    speech.start();
    onProblem(null);
    setListening(true);
  }

  const name = t(listening ? "search.stop" : "search.speak");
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
