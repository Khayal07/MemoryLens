import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { ErrorNotice, Loading, Notice, useErrorText } from "../components/Notice";
import Poster from "../components/Poster";
import { useI18n } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { useOnce, useTitle } from "../lib/hooks";
import { webUrl } from "../lib/links";
import type { Collection, SavedItem } from "../lib/types";

/** A change to a collection, after which the list is loaded again. */
function useChange<T>(change: (value: T) => Promise<unknown>, onSuccess?: () => void) {
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: change,
    onSuccess,
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["collections"] }),
  });
  return { ...mutation, mutate: useOnce(mutation.mutate) };
}

export default function Collections() {
  const { t } = useI18n();
  const [name, setName] = useState("");
  const collections = useQuery({ queryKey: ["collections"], queryFn: api.collections });
  const create = useChange(api.createCollection, () => setName(""));
  useTitle(t("nav.collections"));

  return (
    <>
      <h1>{t("nav.collections")}</h1>
      <NameForm
        label={t("save.new")}
        button={t("save.create")}
        name={name}
        onName={setName}
        onSubmit={create.mutate}
        busy={create.isPending}
        error={create.error}
      />
      {collections.isPending && <Loading />}
      {collections.isError && (
        <ErrorNotice error={collections.error} retry={() => void collections.refetch()} />
      )}
      {collections.data?.length === 0 && (
        <Notice title={t("collections.empty")}>
          <p>{t("collections.emptyHint")}</p>
        </Notice>
      )}
      {collections.data?.map((collection) => (
        <CollectionSection key={collection.id} collection={collection} />
      ))}
    </>
  );
}

function CollectionSection({ collection }: { collection: Collection }) {
  const { t } = useI18n();
  const errorText = useErrorText();
  const [mode, setMode] = useState<"view" | "rename" | "delete">("view");
  const [name, setName] = useState(collection.name);
  const view = () => setMode("view");
  const rename = useChange((next: string) => api.renameCollection(collection.id, next), view);
  const remove = useChange(() => api.deleteCollection(collection.id));
  const removeItem = useChange((itemId: number) => api.removeFromCollection(collection.id, itemId));
  const error = remove.error ?? removeItem.error;

  return (
    <section className="collection">
      <h2>{collection.name}</h2>
      {mode === "view" && (
        <div className="actions">
          <button
            onClick={() => {
              setName(collection.name);
              rename.reset(); // the error of an earlier try
              setMode("rename");
            }}
          >
            {t("collections.rename")}
          </button>
          <button onClick={() => setMode("delete")}>{t("collections.delete")}</button>
        </div>
      )}
      {mode === "delete" && (
        <div className="actions" role="group">
          <span>{t("collections.confirm", { name: collection.name })}</span>
          <button disabled={remove.isPending} onClick={() => remove.mutate(undefined)}>
            {t("collections.delete")}
          </button>
          <button autoFocus onClick={view}>{t("cancel")}</button>
        </div>
      )}
      {mode === "rename" && (
        <NameForm
          label={t("collections.name")}
          button={t("collections.save")}
          name={name}
          onName={setName}
          onSubmit={rename.mutate}
          busy={rename.isPending}
          onCancel={view}
          error={rename.error}
        />
      )}
      {error && <p className="error" role="alert">{errorText(error)}</p>}

      {collection.items.length === 0 ? (
        <p className="soft">{t("collections.none")}</p>
      ) : (
        <ul className="posters">
          {collection.items.map((item) => (
            <li key={item.item_id}>
              <SavedTitle item={item} />
              <button
                className="remove"
                aria-label={t("collections.remove", { title: item.title })}
                title={t("collections.remove", { title: item.title })}
                disabled={removeItem.isPending}
                onClick={() => removeItem.mutate(item.item_id)}
              >
                <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m7 7 10 10M17 7 7 17" /></svg>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function SavedTitle({ item }: { item: SavedItem }) {
  const source = webUrl(item.source_url);
  const face = (
    <>
      <Poster url={item.image_url} title={item.title} />
      <span className="caption">{item.title}</span>
    </>
  );
  return source ? <a href={source.href} target="_blank" rel="noopener">{face}</a> : face;
}

interface NameFormProps {
  label: string;
  button: string;
  name: string;
  onName: (name: string) => void;
  onSubmit: (name: string) => void;
  onCancel?: () => void;
  busy: boolean;
  error: Error | null;
}

function NameForm({ label, button, name, onName, onSubmit, onCancel, busy, error }: NameFormProps) {
  const { t } = useI18n();
  const errorText = useErrorText();
  function submit(event: FormEvent) {
    event.preventDefault();
    if (name.trim()) onSubmit(name.trim());
  }
  return (
    <form className="inline" onSubmit={submit} onKeyDown={(e) => e.key === "Escape" && onCancel?.()}>
      <input
        aria-label={label}
        placeholder={label}
        maxLength={80}
        autoFocus={!!onCancel}
        value={name}
        onChange={(e) => onName(e.target.value)}
      />
      <button className="quiet" disabled={!name.trim() || busy}>{button}</button>
      {onCancel && <button type="button" className="quiet" onClick={onCancel}>{t("cancel")}</button>}
      {error && <p className="error" role="alert">{errorText(error, { conflict: t("save.taken") })}</p>}
    </form>
  );
}
