// Adresteki #/... kısmını okuyan ve değiştiren tek yer.
export const here = () => location.hash;
export const go = (hash) => {
  location.hash = hash;
};
export const onMove = (run) => addEventListener('hashchange', run);
