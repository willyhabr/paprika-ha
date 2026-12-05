# paprika-ha

An unofficial [Home Assistant](https://www.home-assistant.io/) Integration for Paprika Recipe Manager.

## Features

### Meal Plans

The integration exposes a Calendar Entity for each of the meal types in the app. Meals on the same day are listed in the order they are planned in Paprika, so a main dish comes before its sides.

#### Recipes in calendar events (optional)

Set **Recipe in calendar events** under the integration's **Configure** button (Settings → Devices & services → Paprika) to put each planned meal's recipe in its calendar event description: prep and cook times, servings, ingredients, directions, notes and a link to the original recipe. Meals added as notes, without a recipe, keep just their name. The formats are:

- **None** (default): the description is just the meal name.
- **HTML**: the recipe as HTML.

**Note:** HTML works best with calendar cards that render HTML, such as the [Week Planner card](https://github.com/FamousWolf/week-planner-card), which shows it when you tap an event. Home Assistant's own calendar and most other calendar cards show the HTML tags as plain text.

Recipes are fetched for meals planned from two weeks ago onward, and only re-fetched when they change in Paprika.

### Searching recipes

The **Search recipes** action (`paprika.search_recipes`) finds recipes in your account by name and returns them, for use in scripts and automations: to show a recipe on a dashboard, read it out, or send it to a phone. Names are matched ignoring case and accents, and the best matches come first: the whole name, then names starting with what you searched for, then names with it at the start of a word, anywhere in the name, and last names holding every word of the search in any order. Recipes in the trash are left out.

```yaml
action: paprika.search_recipes
data:
  query: banana bread
  limit: 1
response_variable: found
```

`found.recipes` is a list. Each recipe has `uid`, `name`, `description`, `ingredients`, `directions`, `notes`, `servings`, `prep_time`, `cook_time`, `total_time`, `source`, `source_url`, `photo_url` and `image_url`, as Paprika stores them: ingredients and directions are text with one item per line. `photo_url` is a signed link that Paprika makes expire a few minutes after the recipe is fetched, so a recipe found in the saved library may carry a dead one; Select recipe fetches its recipe afresh for that reason.

The **Select recipe** action (`paprika.select_recipe`) picks the best match the same way and puts it on the **Paprika selected recipe** sensor (`sensor.paprika_selected_recipe`), so a dashboard can show it: the state is the recipe's name, the picture its photo, and the attributes hold the same fields as above. It keeps the last recipe across restarts, and leaves its attributes out of the recorder, since a recipe's text can be long.

```yaml
action: paprika.select_recipe
data:
  query: banana bread
```

A markdown card can then show it:

```yaml
type: markdown
title: "{{ states('sensor.paprika_selected_recipe') }}"
content: |
  {{ state_attr('sensor.paprika_selected_recipe', 'ingredients') }}

  {{ state_attr('sensor.paprika_selected_recipe', 'directions') }}
```

The **Paprika recipes** sensor (`sensor.paprika_recipes`) counts the recipes in the account, leaving out the trash, and lists their names, sorted ignoring case, accents and leading punctuation, in its `recipes` attribute, for a dashboard to show which recipes there are. It mirrors the library fetched for searching, so it stays unknown until a first search; updating the entity (`homeassistant.update_entity`) catches up on recipes changed in Paprika. The names are left out of the recorder.

Paprika's API lists recipes without their names, so the first search fetches every recipe, one at a time; Paprika limits how fast recipes can be fetched, so with a large collection this can take several minutes. The recipes are saved, so later searches, also after a restart, fetch only the recipes that changed. Once you have searched, Home Assistant catches up on changed recipes in the background when it starts.

### Grocery Lists

The integration exposes each grocery list from your Paprika account as a 'todo list' entity in Home Assistant. 

**Note:** Due to how Paprika's API works, deleting an item marks it purchased in the paprika app.

## Installing

The integration is available in [HACS](https://hacs.xyz). After you've installed HACS, simply:

1. Go to HACS, search for 'paprika', and install the extension. Restart Home Assistant. Alternatively, you can click this link to go straight there: [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=rbrunt&repository=paprika-ha)

2. Under "Devices and Service", set up "Paprika", enter your username and password, and you're done!


## Developing

See [DEVELOPING](./DEVELOPING.md) for notes on developing the integration.
