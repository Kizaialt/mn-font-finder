# App guides: steps to test on a real device

Steps below were NOT confirmed by an official vendor help page (checked 2026-12-06).
Note the device, OS version and app version for every check. Fix the guide JSON if the real app differs.

## capcut

- [ ] **iPhone, CapCut (latest App Store version):** open a project › "Text" › "Add text" › "Font". Is there any control to import a .ttf/.otf file (a "+", "Add font", "Import" or similar)? Write down its exact label. If yes, import a MonFont .ttf from the Files app and confirm it appears in the font list.
- [ ] **Android, CapCut (latest Play Store version):** same check. CapCut's own article says an import or plus control *may* exist in the font picker but does not name it. Record the exact label, or confirm it does not exist.
- [ ] **Mobile:** confirm the labels "Text", "Add text", "Font" and the "Favorites" tab still match the current app (they come from CapCut's help article, which may be out of date).
- [ ] **Windows and Mac, CapCut desktop:** sign in › "Space". Is there a "Fonts" area with "Upload font"? Which account type shows it (free / Pro / team)? Upload a MonFont .ttf and confirm it appears under "Font" in a project.
- [ ] **Windows and Mac, CapCut desktop:** does CapCut list fonts installed on the computer (installed via "Install for all users" / Font Book)? Install a MonFont font, restart CapCut, look for it.
- [ ] **Captions:** for auto-captions (mobile and desktop), can the caption font be changed to an imported or system font? Exact menu path.
- [ ] **CapCut Web:** can a font be uploaded in the browser editor at all?
- [ ] Type «Өө Үү ₮» in CapCut with a font that lacks Ө/Ү: does CapCut show a fallback glyph (different shape), a box, or nothing? Adjust the "Монгол үсгээ шалгах" note if it is not a fallback.

## canva

- [ ] **Desktop:** walk through "Brand" › "Fonts" › "Add to category" › "Upload a font" › "Choose files" › "Open" on a paid account. Record the exact text of the confirm step (is it a licence checkbox, a "Yes, upload away!"-type button, or something else?) and put the wording in the guide.
- [ ] **Mobile (iPhone and Android):** "More" › "Brand" › "Fonts" › add icon › "Upload a font" › "Choose files" › "Open". Confirm each label and the confirm step.
- [ ] **Canva Free:** confirm what a Free user sees when trying to upload (lock/upsell). Confirm the font name on the toolbar opens the font list, and that searching a MonFont-listed family by name works.
- [ ] Upload a MonFont MN edition .ttf (OFL) and confirm Canva accepts it (no embedding-licence error).

## iphone

- [ ] Confirm "Settings" › "General" › "Fonts" exists on the current iOS/iPadOS version and lists fonts installed by an app.
- [ ] Confirm whether a .ttf in the Files app can be installed system-wide without a font-installer app (expected: no).
- [ ] Premiere on iPhone: confirm "Style" › font browser › "More options" (top-left) › "Add your own font" and that a MonFont .ttf imports and shows Ө/Ү correctly.
- [ ] Optional: which common free apps (Pages, Keynote, Word for iPhone) can use a font installed by a font-installer app.

## android

- [ ] **Pixel / stock Android 15-16:** confirm Settings has no font-style or font-file option (only size, bold, outline/high-contrast text).
- [ ] **Samsung Galaxy (One UI version?):** confirm "Font size and style" › "Font style" › "Download fonts" › Galaxy Store › "Install". Can a .ttf file be installed directly? (expected: no)
- [ ] Do any Galaxy Store fonts include Ө, Ү? Check two or three with «Өө Үү ₮».
- [ ] Other makers (Xiaomi/HyperOS Themes, OPPO/realme, Huawei Themes): is there a theme-store font option, and can a .ttf be applied? Only add to the guide if the maker's own support page confirms it.

## windows-mac

- [ ] **Windows 11:** right-click a .ttf. Is "Install for all users" in the first menu or only under "Show more options"? Update the step if it is hidden.
- [ ] **Windows 11:** right-click a .zip. Is the label "Extract All..." rather than "Extract"? Update the step wording.
- [ ] **Windows 11:** Settings › Personalization › Fonts has a drag-and-drop box ("Drag and drop to install"?). Not on Microsoft's page, so left out of the guide. Confirm the label, and whether a dropped font installs for the current user only.
- [ ] **Windows:** is a UAC "Yes" prompt shown for "Install for all users"? (Microsoft's page says "if prompted".)
- [ ] **Mac:** confirm the Install dialog button label after double-clicking a .ttf on the current macOS.
- [ ] monfont.space: confirm «Фонтоо шалгах» in Chrome and Edge finds a font just installed with "Install for all users" (and after sign-out/sign-in).

## office-adobe

- [ ] **Word and PowerPoint for Mac (Microsoft 365):** Microsoft's page says embedding exists but gives no Mac steps. Find the path (Word › Preferences › Save?) and exact labels; add a Mac step if confirmed.
- [ ] **Word for Windows:** confirm the exact label of the second checkbox ("Do not embed common system fonts") and the heading "Preserve fidelity when sharing this document".
- [ ] Confirm a MonFont MN edition (OFL) embeds in a .docx/.pptx and shows Ө/Ү on a computer that does not have the font.
- [ ] **Photoshop, Illustrator, Premiere Pro (current versions):** install a font while the app is open. Does it appear without restarting? Adjust the "restart" step.
- [ ] **Premiere Pro:** where the font menu is (Essential Graphics / Properties panel) in the current version; Adobe now calls the app "Premiere" on its help pages, check the name users see.
