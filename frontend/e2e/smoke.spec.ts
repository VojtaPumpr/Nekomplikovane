import { expect, test } from "@playwright/test";

test("doctor: search → star → detail → quote → highlight → confirm", async ({ page, isMobile }) => {
  await page.goto("/login");
  await page.getByLabel("Uživatel").fill("lekar");
  await page.getByLabel("Heslo").fill("demo");
  await page.getByRole("button", { name: "Přihlásit" }).click();
  await expect(page.getByText("Vyberte pacienta")).toBeVisible();

  if (isMobile) await page.getByRole("button", { name: "Otevřít seznam pacientů" }).click();
  const nav = page.getByRole("navigation", { name: "Pacienti" }).last();
  await nav.getByLabel("Vyhledat pacienta (jméno, RČ nebo ID)").fill("Procház");
  const results = nav.getByLabel("Výsledky hledání");
  await results.getByRole("button", { name: "Přidat Eva Procházková do Mých pacientů" }).click();
  await expect(nav.getByLabel("Moji pacienti").getByText("Eva Procházková")).toBeVisible();
  await results.getByText("Eva Procházková").click();

  await expect(page.getByRole("heading", { name: "Eva Procházková" })).toBeVisible();
  await expect(page.getByTestId("overall-grade")).toHaveText(/IVa/);

  // click the exact quote -> the day opens with the highlighted text
  const quotes = page.getByTestId(isMobile ? "complications-cards" : "complications-table").getByTestId("quote-complication");
  await quotes.first().click();
  const panel = page.getByTestId("day-panel");
  await expect(panel).toBeVisible();
  const mark = panel.locator("mark[data-kind=complication]").first();
  await expect(mark).toBeVisible();
  await expect(mark).toHaveText("Oligurie, kreatinin 281 µmol/l");

  // confirm a suspected complication (another patient)
  await page.goto("/patients/pat-04");
  const container = page.getByTestId(isMobile ? "complications-cards" : "complications-table");
  const suspected = isMobile
    ? container.locator('[data-testid=complication-card][data-status=ai_suspected]')
    : container.locator('[data-testid=complication-row][data-status=ai_suspected]');
  await expect(suspected).toHaveCount(1);
  await suspected.getByRole("checkbox", { name: "Potvrdit komplikaci" }).click();
  await expect(container.locator('[data-status=confirmed]')).toHaveCount(1);
  await expect(page.getByText("Komplikace potvrzena")).toBeVisible();
  await expect(page.getByTestId("overall-grade")).toHaveText("Clavien–Dindo: IIIb");

  // undo via the toast (restores the AI proposal; also keeps the test repeatable)
  await page.getByRole("button", { name: "Vrátit" }).click();
  await expect(container.locator('[data-status=ai_suspected]')).toHaveCount(1);
  await expect(page.getByTestId("overall-grade")).toHaveText("Clavien–Dindo: II, suspektně IIIb");

  // remove the star again
  if (isMobile) await page.getByRole("button", { name: "Otevřít seznam pacientů" }).click();
  const nav2 = page.getByRole("navigation", { name: "Pacienti" }).last();
  await nav2.getByLabel("Moji pacienti").getByRole("button", { name: "Odebrat Eva Procházková z Mých pacientů" }).click();
  await expect(nav2.getByLabel("Moji pacienti").getByText("Eva Procházková")).toHaveCount(0);
});

test("patient sees only own confirmed results", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Uživatel").fill("pacient");
  await page.getByLabel("Heslo").fill("demo");
  await page.getByRole("button", { name: "Přihlásit" }).click();
  await expect(page.getByRole("heading", { name: "Jana Nováková" })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Pacienti" })).toHaveCount(0);
  await expect(page.locator("[data-status=confirmed]:visible").first()).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Potvrdit komplikaci" })).toHaveCount(0);
});
