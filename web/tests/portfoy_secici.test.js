import { describe, expect, it } from "vitest";
import { portfoySeciciHtml, PORTFOY_TURLERI } from "../src/portfoy_secici.js";

describe("portföy seçici", () => {
  it("üç portföy: benim, deneme, model; açık olan işaretli", () => {
    document.body.innerHTML = portfoySeciciHtml("deneme");
    const linkler = [...document.querySelectorAll("a")];
    expect(linkler.map((a) => a.getAttribute("href"))).toEqual(["#/portfoy", "#/deneme", "#/model"]);
    expect(linkler.map((a) => a.textContent)).toEqual(["Benim", "Deneme", "Model"]);
    expect(linkler[1].getAttribute("aria-current")).toBe("page");
    expect(linkler[0].hasAttribute("aria-current")).toBe(false);
    expect(PORTFOY_TURLERI).toEqual(["portfoy", "deneme", "model"]);
  });
});
