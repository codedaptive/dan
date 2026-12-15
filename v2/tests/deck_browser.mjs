// Browser contracts that need a private global context or the original input objects.
import vm from "node:vm";
import {handleKey} from "../../lib/dan/deck/web/js/keys.js";
import {place} from "../../lib/dan/deck/web/js/place.js";

export function keysPreserveInput(keys, ui, snap) {
  const before = JSON.stringify(ui);
  for (const key of keys) handleKey(key, ui, snap);
  return JSON.stringify(ui) === before;
}

export function afterPlacement(teams, details) {
  place(teams, details);
  return [teams, details];
}

export function loadCheck(source, event, waiting, initial) {
  const listeners = [];
  const selectors = [];
  const placeholder = waiting ? {textContent: initial} : null;
  const window = {
    addEventListener: (type, fn, capture) => listeners.push({type, fn, capture}),
    location: {href: 'http' + '://127.0.0.1:8770/'}
  };
  const document = {querySelector: selector => {
    selectors.push(selector);
    return selector === '#deck .waiting' ? placeholder : null;
  }};
  const context = vm.createContext({window, document, URL, location: window.location});
  vm.runInContext(source, context, {filename: 'loadCheck.js'});
  if (event !== null) {
    const listener = listeners.find(item => item.type === 'error');
    if (listener) listener.fn(event);
  }
  return {
    listeners: listeners.map(({type, capture}) => ({type, capture})),
    selectors,
    text: placeholder && placeholder.textContent
  };
}
