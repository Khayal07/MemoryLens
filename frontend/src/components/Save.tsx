import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useI18n } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { useOnce } from "../lib/hooks";
import type { Collection } from "../lib/types";
import { ErrorNotice, useErrorText } from "./Notice";

/** The user's collections, each with a checkbox, and a field for a new one. */
export default function Save({ itemId }: { itemId: number }) {
  const { t } = useI18n();
  const errorText = useErrorText();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const collections = useQuery({ queryKey: ["collections"], queryFn: api.collections });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["collections"] });
  const has = (collection: Collection) => collection.items.some((item) => item.item_id === itemId);

  const toggle = useMutation({
    mutationFn: (collection: Collection) =>
      has(collection)
        ? api.removeFromCollection(collection.id, itemId)
        : api.addToCollection(collection.id, itemId),
    onSettled: refresh,
  });
  const create = useMutation({
    mutationFn: async () => {
      const collection = await api.createCollection(name.trim());
      await api.addToCollection(collection.id, itemId);
    },
    onSuccess: () => setName(""),
    onSettled: refresh,
  });

  const send = useOnce<void>(create.mutate);
  function submit(event: FormEvent) {
    event.preventDefault();
    if (name.trim()) send();
  }

  if (collections.isPending) return <p className="save soft">{t("loading")}</p>;
  if (collections.isError) {
    return <ErrorNotice error={collections.error} retry={() => void collections.refetch()} />;
  }
  const error = toggle.error ?? create.error;
  return (
    <div className="save">
      {collections.data.length > 0 && (
        <fieldset>
          <legend>{t("save.to")}</legend>
          {collections.data.map((collection) => (
            <label key={collection.id}>
              <input
                type="checkbox"
                checked={has(collection)}
                disabled={toggle.isPending}
                onChange={() => toggle.mutate(collection)}
              />
              {collection.name}
            </label>
          ))}
        </fieldset>
      )}
      <form className="inline" onSubmit={submit}>
        <input
          aria-label={t("save.new")}
          placeholder={t("save.new")}
          maxLength={80}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button className="quiet" disabled={!name.trim() || create.isPending}>{t("save.create")}</button>
      </form>
      <p className="error" role="alert">
        {error && errorText(error, { conflict: t("save.taken") })}
      </p>
    </div>
  );
}
