import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const source = fs.readFileSync(new URL("../chatbot.js", import.meta.url), "utf8");

class FakeElement {
  constructor(tagName) {
    this.tagName = tagName.toUpperCase();
    this.children = [];
    this.className = "";
    this.innerText = "";
    this.value = "";
    this.scrollHeight = 0;
    this.scrollTop = 0;
    this.attributes = {};
  }

  appendChild(child) {
    this.children.push(child);
    return child;
  }

  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }

  getAttribute(name) {
    return this.attributes[name];
  }

  focus() {
    this.focused = true;
  }
}

function createRuntime(inputValue = "") {
  const input = new FakeElement("input");
  input.value = inputValue;
  const chat = new FakeElement("div");
  const options = new FakeElement("div");
  const listeners = {};
  const elements = {
    userInput: input,
    chatMessages: chat,
  };

  const document = {
    activeElement: input,
    addEventListener() {},
    getElementById(id) {
      return elements[id] || null;
    },
    querySelector(selector) {
      return selector === ".chat-options" ? options : null;
    },
    createElement(tagName) {
      return new FakeElement(tagName);
    },
  };
  const window = {
    addEventListener(name, callback) {
      listeners[name] = callback;
    },
    location: { pathname: "/" },
  };
  const context = {
    console,
    document,
    fetch: async () => ({ text: async () => "" }),
    window,
  };

  vm.createContext(context);
  vm.runInContext(source, context);
  return { context, input, chat, listeners };
}

function detect(runtime, message) {
  return vm.runInContext(
    `detectIntent(${JSON.stringify(message.toLowerCase().trim())})`,
    runtime.context,
  );
}

const representativeIntents = {
  hablar: "cómo hablo con mi hija",
  grooming: "grooming",
  contenido: "contenido inapropiado",
  alertas: "señales de alerta",
  controles: "control parental",
  adiccion: "uso excesivo de pantallas",
  estafas: "phishing",
  ciberbullying: "ciberbullying",
  juegos: "roblox",
  compras: "microtransacciones",
  empezar: "por donde empiezo",
  saludo: "hola",
  como_estas: "como estas",
  agradecimiento: "gracias",
  despedida: "chau",
  proyecto: "proyecto deva",
  Deva: "quien sos",
};

test("detecta todas las intenciones representativas", () => {
  const runtime = createRuntime();
  for (const [expected, message] of Object.entries(representativeIntents)) {
    assert.equal(detect(runtime, message)?.name ?? null, expected, message);
  }
});

test("normaliza mayúsculas, minúsculas y acentos como sendMessage", () => {
  const runtime = createRuntime();
  assert.equal(detect(runtime, "GROOMING")?.name, "grooming");
  assert.equal(detect(runtime, "¿QUÉ ES EL GROOMING?")?.name, "grooming");
  assert.equal(detect(runtime, "CÓMO HABLO CON MI HIJA")?.name, "hablar");
});

test("devuelve null para entradas vacías o sin coincidencias", () => {
  const runtime = createRuntime();
  assert.equal(detect(runtime, ""), null);
  assert.equal(detect(runtime, "mensaje completamente irreconocible xyz"), null);
});

test("mantiene la resolución actual de mensajes ambiguos", () => {
  const runtime = createRuntime();
  assert.equal(detect(runtime, "raro")?.name, "grooming");
});

test("sendMessage no agrega nada para una entrada vacía", () => {
  const runtime = createRuntime("   ");
  runtime.context.window.sendMessage();
  assert.equal(runtime.chat.children.length, 0);
});

test("renderiza la entrada del usuario como texto seguro", () => {
  const unsafe = '<img src=x onerror="alert(1)">';
  const runtime = createRuntime(unsafe);
  runtime.context.window.sendMessage();
  assert.equal(runtime.chat.children[0].innerText, unsafe);
  assert.equal(runtime.chat.children[0].innerHTML, undefined);
});

test("mantiene la respuesta local sin depender de servicios externos", () => {
  const runtime = createRuntime("hola");
  runtime.context.window.sendMessage();
  assert.match(runtime.chat.children[1].children[0].innerText, /Hola/);
  assert.doesNotMatch(source, /firebase|firestore|localStorage|sessionStorage/i);
});
