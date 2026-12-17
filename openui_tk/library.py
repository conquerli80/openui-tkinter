"""The component library this renderer exposes to the model.

`prompt()` generates the system-prompt fragment describing every
component, mirroring how the official runtimes turn a library definition
into model instructions.
"""
from __future__ import annotations

# name -> (signature, one-line description)
COMPONENTS: dict[str, tuple[str, str]] = {
    "Stack": ("Stack(children, direction?)", "Layout container; direction is \"column\" (default) or \"row\"."),
    "Card": ("Card(children)", "Bordered panel grouping children."),
    "CardHeader": ("CardHeader(title, subtitle?)", "Card title with optional subtitle."),
    "TextContent": ("TextContent(text)", "Body text."),
    "Text": ("Text(text)", "Inline text."),
    "BoldText": ("BoldText(text)", "Emphasised text."),
    "InlineHeader": ("InlineHeader(text)", "Section heading."),
    "MarkDownRenderer": ("MarkDownRenderer(markdown)", "Markdown rendered as styled text."),
    "CodeBlock": ("CodeBlock(code, language?)", "Monospace code block."),
    "Callout": ("Callout(title, text)", "Highlighted notice box."),
    "TextCallout": ("TextCallout(text)", "Highlighted one-line notice."),
    "Separator": ("Separator()", "Horizontal divider."),
    "Badge": ("Badge(text)", "Small status pill."),
    "Progress": ("Progress(value, max?)", "Progress bar; max defaults to 100."),
    "Image": ("Image(src, alt?)", "Image placeholder with alt text (no network fetch)."),
    "Table": ("Table(columns)", "Data table built from Col definitions."),
    "Col": ("Col(label, values, type?)", "Table column; values is an array, type may be \"number\"."),
    "BarChart": ("BarChart(labels, series)", "Bar chart drawn on a native canvas."),
    "LineChart": ("LineChart(labels, series)", "Line chart drawn on a native canvas."),
    "PieChart": ("PieChart(labels, values)", "Pie chart drawn on a native canvas."),
    "Series": ("Series(name, values)", "One named data series for a chart."),
    "Tabs": ("Tabs(items)", "Tabbed container of TabItem."),
    "TabItem": ("TabItem(label, children)", "One tab page."),
    "Accordion": ("Accordion(items)", "Collapsible sections."),
    "AccordionItem": ("AccordionItem(title, children)", "One collapsible section."),
    "Steps": ("Steps(items)", "Numbered step list."),
    "StepsItem": ("StepsItem(title, text?)", "One step."),
    "Carousel": ("Carousel(children)", "Paged container with prev/next buttons."),
    "Modal": ("Modal(title, children)", "Dialog opened from a button."),
    "Form": ("Form(children)", "Form grouping FormControl rows."),
    "FormControl": ("FormControl(label, input)", "Labelled form row."),
    "Input": ("Input($state, placeholder?)", "Text entry bound to a $variable."),
    "Select": ("Select($state, options)", "Dropdown bound to a $variable."),
    "Checkbox": ("Checkbox($state, label)", "Checkbox bound to a $variable."),
    "Slider": ("Slider($state, min, max)", "Slider bound to a $variable."),
    "Button": ("Button(label, action?)", "Button; action is @Set(...), a Mutation, or @OpenUrl(...)."),
}


def prompt() -> str:
    lines = [
        "Answer in OpenUI Lang: one assignment statement per line, "
        "`root = Stack([...])` first, forward references allowed, "
        "positional arguments only. Declare reactive state with "
        "`$name = default` and bind form controls to it. "
        "Built-ins: @Count, @Sum, @Avg, @Min, @Max, @Round, @Filter, "
        "@Sort, @Each, @Set. Data: Query(\"tool\", {args}, default).",
        "",
        "Components:",
    ]
    for signature, description in COMPONENTS.values():
        lines.append(f"- {signature} — {description}")
    return "\n".join(lines)
