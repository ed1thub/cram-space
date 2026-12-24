import { mkdirSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { renderToStaticMarkup } from "react-dom/server"
import { Button } from "./components/shadcn/button"
import { Card, CardContent } from "./components/shadcn/card"
import { SidebarMenu, SidebarMenuItem, SidebarMenuLink } from "./components/shadcn/sidebar"

const output = new URL("../../templates/components/shadcn/", import.meta.url)
mkdirSync(output, { recursive: true })
const write = (name: string, content: string) =>
  writeFileSync(fileURLToPath(new URL(name, output)), `${content}\n`, "utf8")

function pair(name: string, markup: string) {
  const [start, end, extra] = markup.split("__CONTENT__")
  if (!start || !end || extra !== undefined) throw new Error(`Invalid ${name} content marker`)
  write(`${name}_start.html`, start)
  write(`${name}_end.html`, end)
}

pair("card", renderToStaticMarkup(<Card className="card"><CardContent>__CONTENT__</CardContent></Card>))
pair("sidebar_menu", renderToStaticMarkup(<SidebarMenu className="nav-menu">__CONTENT__</SidebarMenu>))

write("sidebar_link.html", renderToStaticMarkup(
  <SidebarMenuItem><SidebarMenuLink href="__URL__" data-active="__ACTIVE__" className="nav-link">
    __ICON__<span>__LABEL__</span>
  </SidebarMenuLink></SidebarMenuItem>
).replace('href="__URL__"', 'href="{{ item_url }}"')
  .replace('data-active="__ACTIVE__"', '{% if active %}data-active="" aria-current="page"{% endif %}')
  .replace("__ICON__", "{% include 'components/shadcn/icon.html' with name=icon %}")
  .replace("__LABEL__", "{{ label }}"))

write("logout_button.html", renderToStaticMarkup(
  <Button variant="ghost" size="lg" type="submit" className="nav-logout">__ICON__<span>Log out</span></Button>
).replace("__ICON__", "{% include 'components/shadcn/icon.html' with name='logout' %}"))
