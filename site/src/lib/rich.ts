/** Plain text of a string marked up for Rich (term markers removed): for aria labels, keys and CSV. */
export const plain = (s: string) => s.replace(/\[\[([^|\]]+)(?:\|([^\]]+))?\]\]/g, (_, k: string, t?: string) => t ?? k);
