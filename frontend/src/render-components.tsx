import { mkdirSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { renderToStaticMarkup } from "react-dom/server"
import { Alert, AlertDescription } from "./components/reui/alert"
import { Badge, type BadgeProps } from "./components/reui/badge"
import { Frame, FramePanel } from "./components/reui/frame"

const output = new URL("../../templates/components/reui/", import.meta.url)
mkdirSync(output, { recursive: true })
const write = (name: string, content: string) =>
  writeFileSync(fileURLToPath(new URL(name, output)), `${content}\n`, "utf8")

const badgeVariants: { states: string[]; variant: BadgeProps["variant"] }[] = [
  { states: ["available", "checked_in", "checked-in", "completed"], variant: "success-light" },
  { states: ["reserved"], variant: "warning-light" },
  { states: ["overdue", "missed", "missed-check-in"], variant: "destructive-light" },
  { states: ["released"], variant: "info-light" },
]

function badge(variant: BadgeProps["variant"]) {
  return renderToStaticMarkup(
    <Badge variant={variant} className="availability" data-status="__STATE__">__LABEL__</Badge>,
  ).replace("__STATE__", "{{ state }}").replace("__LABEL__", "{{ label }}")
}

write("badge.html", badgeVariants.map(({ states, variant }, index) => {
  const condition = states.map(state => `state == '${state}'`).join(" or ")
  return `{% ${index === 0 ? "if" : "elif"} ${condition} %}${badge(variant)}`
}).join("\n") + `\n{% else %}${badge("outline")}{% endif %}`)

const alertTones = ["success", "warning", "destructive"] as const
function alert(tone: typeof alertTones[number] | "default") {
  return renderToStaticMarkup(
    <Alert variant={tone} role={tone === "warning" || tone === "destructive" ? "alert" : "status"}>
      <AlertDescription>__MESSAGE__</AlertDescription>
    </Alert>,
  ).replace("__MESSAGE__", "{{ message }}")
}

write("alert.html", alertTones.map((tone, index) =>
  `{% ${index === 0 ? "if" : "elif"} tone == '${tone}' %}${alert(tone)}`,
).join("\n") + `\n{% else %}${alert("default")}{% endif %}`)

const frame = renderToStaticMarkup(<Frame spacing="default"><FramePanel>__FRAME_CONTENT__</FramePanel></Frame>)
const parts = frame.split("__FRAME_CONTENT__")
const [start, end] = parts
if (!start || !end || parts.length !== 2) {
  throw new Error("ReUI Frame must contain exactly one template content marker.")
}
write("frame_start.html", start)
write("frame_end.html", end)
