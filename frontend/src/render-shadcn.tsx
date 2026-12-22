import { mkdirSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { renderToStaticMarkup } from "react-dom/server"
import { Button, buttonVariants } from "./components/shadcn/button"
import { Card, CardContent } from "./components/shadcn/card"
import { Separator } from "./components/shadcn/separator"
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

pair("card", renderToStaticMarkup(<Card className="sketch-card"><CardContent>__CONTENT__</CardContent></Card>))
pair("sidebar_menu", renderToStaticMarkup(<SidebarMenu className="sketch-sidebar-menu">__CONTENT__</SidebarMenu>))

write("sidebar_link.html", renderToStaticMarkup(
  <SidebarMenuItem><SidebarMenuLink href="__URL__" data-active="__ACTIVE__" className="sidebar-link">
    __ICON__<span>__LABEL__</span>
  </SidebarMenuLink></SidebarMenuItem>
).replace('href="__URL__"', 'href="{{ item_url }}"')
  .replace('data-active="__ACTIVE__"', '{% if active %}data-active="" aria-current="page"{% endif %}')
  .replace("__ICON__", "{% include 'components/shadcn/icon.html' with name=icon %}")
  .replace("__LABEL__", "{{ label }}"))

write("separator.html", renderToStaticMarkup(<Separator className="sidebar-separator" />))

write("menu_toggle.html", renderToStaticMarkup(
  <Button variant="outline" size="lg" type="button" id="menu-toggle" className="sidebar-toggle"
    aria-expanded={true} aria-controls="app-sidebar-nav" aria-label="Toggle navigation">__ICON__<span>Menu</span></Button>
).replace("__ICON__", "{% include 'components/shadcn/icon.html' with name='menu' %}"))

write("logout_button.html", renderToStaticMarkup(
  <Button variant="ghost" size="lg" type="submit" className="sidebar-logout">__ICON__<span>Logout</span></Button>
).replace("__ICON__", "{% include 'components/shadcn/icon.html' with name='logout' %}"))

write("action_link.html", renderToStaticMarkup(
  <a href="__URL__" data-slot="button" className={buttonVariants({variant:"outline",size:"lg",className:"sketch-action"})}>__LABEL__<span className="link-arrow" aria-hidden="true">↗</span></a>
).replace('href="__URL__"', 'href="{{ action_url }}"').replace("__LABEL__", "{{ action_label }}"))
