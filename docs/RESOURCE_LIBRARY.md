# Resource library

Each video should leave the studio with more to reuse. The library is not a separate database: it is the
sum of what the studio already declares (this repository's capability registry, each pack's `style.json`,
each asset's `metadata.json`), made searchable in one place.

```sh
npm run library:search -- "wind grass" --style celestial    # what that style can use
npm run library:search -- --style celestial                 # everything available to it
npm run library:candidates                                  # made in projects, waiting for a decision
npm run library:check                                       # validates the assets (also in CI)
```

Descriptions are written in English, so search in English. Two or three plain words work best.

## Before creating anything

Results come in the order in which they should be considered:

1. **Core Engine**: does a capability already do it?
2. **The selected Style Pack**, including the packs it extends or depends on.
3. **Shared assets** and the style's own assets.
4. **Things made in other projects**. They are not promoted: copy and adapt one, or promote it first.
5. Adapt the closest match.
6. Create something new.

Reuse serves the video. If the closest match would make a scene weaker, create something new and write that
down as the reason; "it did not suit the picture" is a valid answer.

## The resource plan of a project

`resources.json` has one entry per need:

```json
{
  "id": "light-wave",
  "need": "A light wave drawn at its true relative wavelength",
  "category": "components",
  "scenes": ["white-light"],
  "searched": ["light wave", "sine wave"],
  "considered": [{ "ref": "core:animation.path-morph", "why": "Morphs outlines; a moving sine is one function." }],
  "decision": "create",
  "reason": "Nothing in the library draws a wave from a wavelength.",
  "output": "scenes/LightWave.tsx"
}
```

`npm run project:check` compares the plan with the library. It reports a resource that does not exist, that
the selected style cannot use, that belongs to another project, that is deprecated or still research, and a
new creation when its search now finds a match nobody considered.

### Addresses

| Address | Meaning |
|---|---|
| `core:typography.layout` | Engine capability |
| `style:<pack>/<category>/<id>` | Resource of a Style Pack |
| `asset:shared/<id>` | Shared asset |
| `asset:style/<pack>/<id>` · `asset:project/<project>/<id>` | Asset owned by a pack or a project |
| `project:<project>/<need>` | Something made for a video and not yet promoted |

## Promotion

Everything a project adapts or creates needs a decision before the video is delivered: promote it, or decline
and say why. Nothing is promoted automatically.

1. **Propose**: `promotion.state: "proposed"`. It now appears in `library:candidates` and in searches of other
   projects.
2. **Evaluate** the five checks. Each needs evidence such as a test, a render or a document:

   | Check | Question |
   |---|---|
   | `general` | Useful beyond this video, with no project text, timing or colours built in? |
   | `technical` | Deterministic, tested, acceptable render cost? |
   | `visual` | Inspected in real renders, in a second context where possible? |
   | `documented` | Usage, parameters and limits written down? |
   | `metadata` | Id, category, status, rights and compatible styles recorded? |

3. **Choose the destination**:

   | Target | For | How |
   |---|---|---|
   | `core` | Style-independent code | Move to `core/`, add tests, the capability id, a registry row and a minor engine version |
   | `style:<id>` | Anything with an artistic look | Move to the pack and add it to its `style.json`; the pack's owner reviews it |
   | `shared-asset` | Files any style may use | Move to `assets/shared/<id>/` and set `scope: "shared"` ([ASSETS.md](ASSETS.md)) |
   | `shared-library` | Components several styles share, too specific for the engine | A Style Pack of kind `library` that others list in `dependencies`. None exists yet: create it with its first resource |

4. **Review**: someone other than the author checks the evidence and records `review`. A resource with an
   artistic look needs the owner's approval before its status may be `approved`.
5. **Promote** in a pull request that moves the files and replaces the project's copy with an import. Then set
   `state: "promoted"` and `ref` to the new address.

A delivered video keeps working after a promotion because its render record names the commit it was made from.
