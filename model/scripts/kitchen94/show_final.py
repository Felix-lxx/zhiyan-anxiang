"""Open the saved kitchen scene for review. Never save UI or file changes."""
import traceback
from pathlib import Path
import bpy


def open_gallery():
    scripts = Path(__file__).resolve().parent
    folder = scripts.parents[2] / "images" / "厨房火灾" / "终版验收"
    marker = scripts / "opened_final.txt"
    marker.write_text(bpy.data.filepath + "\n", encoding="utf-8")
    hero = "起火全景"
    details = ("挂具斜看","挂具正面","袋底检查","日常全景", "锅灶近景", "餐区", "椅背结", "菜袋", "柜脚毛巾",
               "挂历", "灶墙无烟", "调料特写", "壶与饭锅", "餐桌器物", "绿萝", "窗边")
    state = {"step": 0, "wait": 0}

    def log(message):
        with marker.open("a", encoding="utf-8") as stream:
            stream.write(message + "\n")

    def editor(win):
        return max((a for a in win.screen.areas if a.type in {"IMAGE_EDITOR", "VIEW_3D"}),
                   key=lambda a: a.width * a.height)

    def advance():
        state["wait"] += 1
        if state["wait"] > 36:
            raise RuntimeError("Timed out waiting for the review workspace or image region")
        if not bpy.context.window_manager.windows:
            return 0.3
        if state["step"] == 0:
            win = bpy.context.window_manager.windows[0]
            if not (folder / (hero + ".png")).is_file():
                raise FileNotFoundError(str(folder / (hero + ".png")))
            model = win.workspace
            alternatives = [w for w in bpy.data.workspaces if w != model and
                            any(a.type in {"IMAGE_EDITOR", "VIEW_3D"}
                                for s in w.screens for a in s.areas)]
            # Prefer an existing image editor. Change the area only after activation.
            review = next((w for w in alternatives if w.name in ("Rendering", "渲染")), None)
            if review is None:
                review = next((w for w in alternatives if any(a.type == "IMAGE_EDITOR"
                              for s in w.screens for a in s.areas)), alternatives[0])
            model.name = "模型编辑"
            review.name = "渲染全景"
            sequence = []
            options = [w for w in alternatives if w!=review and w.screens and any(a.type=='VIEW_3D' for a in w.screens[0].areas)]
            for names,title,pic in [(('Modeling','建模'),'挂具验收','挂具斜看'),(('Sculpting','雕刻'),'灶墙验收','锅灶近景'),(('Animation','动画'),'菜袋验收','菜袋')]:
                if not options or not (folder/(pic+'.png')).is_file():continue
                chosen=next((w for w in options if w.name in names),options[0])
                options.remove(chosen)
                chosen.name=title
                sequence.append((chosen,pic))
            sequence.append((review,hero))
            first,picture=sequence.pop(0)
            state.update(step=1, win=win, review=first, picture=picture, sequence=sequence, original=win.screen.as_pointer())
            win.workspace = first
            return 0.65

        win = state["win"]
        if win.workspace != state["review"] or win.screen.as_pointer() == state["original"]:
            return 0.2
        area = editor(win)
        if state["step"] == 1:
            if area.type != "IMAGE_EDITOR":
                area.type = "IMAGE_EDITOR"
            state["step"] = 2
            return 0.25
        if area.type != "IMAGE_EDITOR":
            return 0.2
        space = area.spaces.active
        if state["step"] == 2:
            for label in details:
                path = folder / (label + ".png")
                if path.is_file():
                    try:
                        bpy.data.images.load(str(path), check_existing=True)
                    except RuntimeError as ex:
                        log(str(ex))
            image = bpy.data.images.load(str(folder / (state["picture"] + ".png")), check_existing=True)
            space.image = image
            for prop, value in (("show_region_ui", False), ("show_region_toolbar", False),
                                ("use_image_pin", True)):
                if hasattr(space, prop):
                    setattr(space, prop, value)
            area.tag_redraw()
            state.update(step=3, image=image)
            return 0.35

        region = next((r for r in area.regions if r.type == "WINDOW"), None)
        if region is None or min(region.width, region.height) < 50:
            return 0.2
        if space.image != state["image"]:
            raise RuntimeError("Image editor lost the selected preview")
        with bpy.context.temp_override(window=win, screen=win.screen, area=area, region=region):
            if not bpy.ops.image.view_all.poll():
                return 0.2
            if "FINISHED" not in bpy.ops.image.view_all(fit_view=True):
                return 0.2
        area.tag_redraw()
        log(f"READY {win.workspace.name} {space.image.name} {tuple(space.image.size)}"
            f" {len(win.scene.objects)} objects")
        if state["sequence"]:
            nex,picture=state["sequence"].pop(0)
            state.update(step=1, review=nex, picture=picture, wait=0, original=win.screen.as_pointer())
            win.workspace=nex
            return 0.56
        return None

    def tick():
        try:
            return advance()
        except Exception:
            log(traceback.format_exc())
            return None

    bpy.app.timers.register(tick, first_interval=0.72)


open_gallery()
