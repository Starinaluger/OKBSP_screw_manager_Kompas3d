# Менеджер крепежа и материалов ОКБСП

Точки входа — `client.pyw` и `okbsp_desktop.py`. Оба запускают одни и те же блоки по порядку номеров в общем пространстве имён.

Проверка — `python bundle.py`. Сборка — `python -m PyInstaller OKBSP.spec` (прежнее окно) или `OKBSP-HTML.spec` (окно на HTML). Обновление карты — `python codemap.py`.

## Блоки клиента

### [01-startup](src/py/01-startup.py)

- [px](src/py/01-startup.py#L60)
- [font](src/py/01-startup.py#L61)

### [02-widgets](src/py/02-widgets.py)

- [frame](src/py/02-widgets.py#L1)
- [panel](src/py/02-widgets.py#L4)
- [label](src/py/02-widgets.py#L9)
- [CopyableHeading](src/py/02-widgets.py#L14)
- [copyable_name](src/py/02-widgets.py#L34)
- [button](src/py/02-widgets.py#L45)
- [button_style](src/py/02-widgets.py#L57)

### [03-header](src/py/03-header.py)

- [change_section](src/py/03-header.py#L12)
- [paint_sections](src/py/03-header.py#L30)
- [header_action](src/py/03-header.py#L46)
- [toggle_pin](src/py/03-header.py#L62)

### [04-transparency-undo](src/py/04-transparency-undo.py)

- [lamp_percent](src/py/04-transparency-undo.py#L3)
- [lamp_caption](src/py/04-transparency-undo.py#L7)
- [solid_caption](src/py/04-transparency-undo.py#L10)
- [lamp_hint](src/py/04-transparency-undo.py#L13)
- [solid_hint](src/py/04-transparency-undo.py#L16)
- [set_lamp_percent](src/py/04-transparency-undo.py#L19)
- [ask_lamp_percent](src/py/04-transparency-undo.py#L24)
- [lamp_menu](src/py/04-transparency-undo.py#L29)
- [drop_lamp](src/py/04-transparency-undo.py#L40)
- [material_opacity](src/py/04-transparency-undo.py#L55)
- [drop_solid](src/py/04-transparency-undo.py#L65)
- [lamp_control](src/py/04-transparency-undo.py#L89)
- [announce](src/py/04-transparency-undo.py#L110)
- [remember_change](src/py/04-transparency-undo.py#L114)
- [refresh_undo](src/py/04-transparency-undo.py#L119)
- [undo_change](src/py/04-transparency-undo.py#L123)
- [undo_key](src/py/04-transparency-undo.py#L143)

### [05-navigation](src/py/05-navigation.py)

- [choose_mode](src/py/05-navigation.py#L34)
- [paint_modes](src/py/05-navigation.py#L48)
- [mark_navigation](src/py/05-navigation.py#L76)

### [06-tabs](src/py/06-tabs.py)

- [capture_tab](src/py/06-tabs.py#L1)
- [save_tabs](src/py/06-tabs.py#L13)
- [restore_tabs](src/py/06-tabs.py#L20)
- [toggle_tab_lock](src/py/06-tabs.py#L45)
- [configure_tab_color](src/py/06-tabs.py#L54)
- [tint_tab](src/py/06-tabs.py#L77)
- [tab_caption](src/py/06-tabs.py#L86)
- [fit_tab_title](src/py/06-tabs.py#L95)
- [layout_tabs](src/py/06-tabs.py#L99)
- [sync_tab_title](src/py/06-tabs.py#L132)
- [paint_tab](src/py/06-tabs.py#L139)
- [draw_browser_tabs](src/py/06-tabs.py#L153)

### [07-tree-layout](src/py/07-tree-layout.py)

- [manager_styles](src/py/07-tree-layout.py#L2)
- [report](src/py/07-tree-layout.py#L12)
- [refresh](src/py/07-tree-layout.py#L15)
- [export_fasteners](src/py/07-tree-layout.py#L22)
- [scrolled](src/py/07-tree-layout.py#L45)
- [save_window_size](src/py/07-tree-layout.py#L106)
- [fit_tree_width](src/py/07-tree-layout.py#L115)
- [drag_splitter](src/py/07-tree-layout.py#L120)
- [label_width](src/py/07-tree-layout.py#L132)
- [schedule_columns](src/py/07-tree-layout.py#L136)
- [fit_tree_columns](src/py/07-tree-layout.py#L140)

### [08-notes](src/py/08-notes.py)

- [load_notes](src/py/08-notes.py#L20)
- [edit_note](src/py/08-notes.py#L29)
- [NoteBar](src/py/08-notes.py#L40)
- [refresh_notes](src/py/08-notes.py#L113)

### [09-screw-preview](src/py/09-screw-preview.py)

- [family_drive](src/py/09-screw-preview.py#L1)
- [draw](src/py/09-screw-preview.py#L5)
- [section](src/py/09-screw-preview.py#L12)
- [family_caption](src/py/09-screw-preview.py#L17)
- [original_caption](src/py/09-screw-preview.py#L23)
- [caption_id](src/py/09-screw-preview.py#L42)
- [card_detail](src/py/09-screw-preview.py#L49)
- [visible_caption](src/py/09-screw-preview.py#L52)
- [mass_standard](src/py/09-screw-preview.py#L55)

### [10-sizes](src/py/10-sizes.py)

- [seat_tip](src/py/10-sizes.py#L1)
- [choose](src/py/10-sizes.py#L5)
- [size_menu](src/py/10-sizes.py#L19)
- [SizeStrip](src/py/10-sizes.py#L42)

### [11-materials](src/py/11-materials.py)

- [material_fields](src/py/11-materials.py#L1)
- [catalog_pair](src/py/11-materials.py#L17)
- [update_catalog_material](src/py/11-materials.py#L22)
- [refresh_material_choices](src/py/11-materials.py#L39)
- [choose_shared_material](src/py/11-materials.py#L51)
- [display_name](src/py/11-materials.py#L117)
- [assembly_name](src/py/11-materials.py#L120)

### [12-placement](src/py/12-placement.py)

- [perform](src/py/12-placement.py#L1)
- [placement_folders](src/py/12-placement.py#L7)
- [placement_settings_dialog](src/py/12-placement.py#L20)
- [watch_placement](src/py/12-placement.py#L81)
- [run](src/py/12-placement.py#L112)
- [finalize_insert_after_click](src/py/12-placement.py#L207)

### [13-hardware](src/py/13-hardware.py)

- [nominal](src/py/13-hardware.py#L33)
- [show_details](src/py/13-hardware.py#L37)
- [custom_assembly_name](src/py/13-hardware.py#L51)
- [refresh_hardware](src/py/13-hardware.py#L103)
- [change_hardware_d](src/py/13-hardware.py#L111)
- [choose_hardware](src/py/13-hardware.py#L114)
- [show_hardware](src/py/13-hardware.py#L130)
- [use_catalog_row](src/py/13-hardware.py#L149)
- [normalize](src/py/13-hardware.py#L160)
- [sort_rows](src/py/13-hardware.py#L163)
- [row_sort_key](src/py/13-hardware.py#L169)
- [display_rows](src/py/13-hardware.py#L177)

### [14-picker](src/py/14-picker.py)

- [open_pick_menu](src/py/14-picker.py#L26)
- [FilterWheel](src/py/14-picker.py#L36)
- [layout_pick_controls](src/py/14-picker.py#L108)
- [update_pick_grades](src/py/14-picker.py#L126)
- [matching_materials](src/py/14-picker.py#L137)

### [15-matching](src/py/15-matching.py)

- [family_shape](src/py/15-matching.py#L1)
- [pitch_matches](src/py/15-matching.py#L8)
- [matching_sizes](src/py/15-matching.py#L15)
- [matches_family](src/py/15-matching.py#L25)
- [schematic_preview](src/py/15-matching.py#L28)
- [hardware_candidates](src/py/15-matching.py#L43)
- [pick_tip](src/py/15-matching.py#L67)
- [set_pick_kind](src/py/15-matching.py#L70)
- [pick_matches](src/py/15-matching.py#L97)
- [cancel_pick](src/py/15-matching.py#L110)
- [invalidate_pick](src/py/15-matching.py#L116)
- [finish_pick](src/py/15-matching.py#L124)
- [can_pick_by_head](src/py/15-matching.py#L131)
- [refresh_pick_preview](src/py/15-matching.py#L135)
- [update_selection](src/py/15-matching.py#L187)
- [reset_selection](src/py/15-matching.py#L196)
- [selection_mode](src/py/15-matching.py#L209)
- [catalog_mode](src/py/15-matching.py#L219)

### [16-workspaces](src/py/16-workspaces.py)

- [switch_workspace](src/py/16-workspaces.py#L1)
- [open_picked_standard](src/py/16-workspaces.py#L57)
- [activate_browser_tab](src/py/16-workspaces.py#L84)
- [new_browser_tab](src/py/16-workspaces.py#L88)
- [close_browser_tab](src/py/16-workspaces.py#L99)
- [close_active_browser_tab](src/py/16-workspaces.py#L114)
- [search_placeholder](src/py/16-workspaces.py#L119)
- [schedule_tab_search](src/py/16-workspaces.py#L127)
- [apply_tab_search](src/py/16-workspaces.py#L138)
- [focus_tab_search](src/py/16-workspaces.py#L154)
- [screw_folder](src/py/16-workspaces.py#L157)

### [17-custom-card](src/py/17-custom-card.py)

- [edit_standard_name](src/py/17-custom-card.py#L62)

### [18-custom-preview](src/py/18-custom-preview.py)

- [active_card](src/py/18-custom-preview.py#L9)
- [change_execution](src/py/18-custom-preview.py#L15)
- [own_node](src/py/18-custom-preview.py#L27)
- [show_own_description](src/py/18-custom-preview.py#L30)
- [edit_own_description](src/py/18-custom-preview.py#L36)
- [paint_own_preview](src/py/18-custom-preview.py#L45)
- [selected_own_views](src/py/18-custom-preview.py#L56)
- [set_own_orientation](src/py/18-custom-preview.py#L61)
- [own_view_menu](src/py/18-custom-preview.py#L72)
- [show_own_preview](src/py/18-custom-preview.py#L87)
- [show_own](src/py/18-custom-preview.py#L109)
- [own_values](src/py/18-custom-preview.py#L165)
- [choose_own_size](src/py/18-custom-preview.py#L170)
- [update_own_size](src/py/18-custom-preview.py#L174)

### [19-custom-library](src/py/19-custom-library.py)

- [update_own_tree](src/py/19-custom-library.py#L1)
- [record_name](src/py/19-custom-library.py#L16)
- [add_own_section](src/py/19-custom-library.py#L20)
- [configure_own](src/py/19-custom-library.py#L24)
- [change_visibility](src/py/19-custom-library.py#L76)
- [hide_folder](src/py/19-custom-library.py#L87)
- [restore_folder](src/py/19-custom-library.py#L101)
- [remove_own](src/py/19-custom-library.py#L106)
- [own_commands](src/py/19-custom-library.py#L113)
- [load_own_catalog](src/py/19-custom-library.py#L143)
- [insert_own_nodes](src/py/19-custom-library.py#L149)

### [20-gallery](src/py/20-gallery.py)

- [folder_rows](src/py/20-gallery.py#L1)
- [visit_card](src/py/20-gallery.py#L7)
- [render_card](src/py/20-gallery.py#L18)
- [sync_captions](src/py/20-gallery.py#L67)
- [edit_caption](src/py/20-gallery.py#L77)

### [21-catalog](src/py/21-catalog.py)

- [show_category](src/py/21-catalog.py#L1)
- [stamp](src/py/21-catalog.py#L77)
- [load_catalog](src/py/21-catalog.py#L80)
- [reload_tree](src/py/21-catalog.py#L105)

### [22-search-watch](src/py/22-search-watch.py)

- [index_note_search](src/py/22-search-watch.py#L1)
- [filter_catalog_tree](src/py/22-search-watch.py#L10)
- [first_search_result](src/py/22-search-watch.py#L23)
- [retain_favorites](src/py/22-search-watch.py#L32)
- [refresh_favorites](src/py/22-search-watch.py#L43)
- [name_stamp](src/py/22-search-watch.py#L50)
- [caption_update](src/py/22-search-watch.py#L57)
- [check_files](src/py/22-search-watch.py#L63)
- [watch](src/py/22-search-watch.py#L70)

### [23-settings](src/py/23-settings.py)

- [update_theme_icon](src/py/23-settings.py#L1)
- [toggle_theme](src/py/23-settings.py#L4)
- [refresh_appearance](src/py/23-settings.py#L9)
- [open_settings](src/py/23-settings.py#L35)
- [restart_scale](src/py/23-settings.py#L38)
- [restart_with_library](src/py/23-settings.py#L58)
- [theme_menu](src/py/23-settings.py#L69)
- [minimum_window](src/py/23-settings.py#L72)
- [resize_content](src/py/23-settings.py#L77)
- [commit_selection](src/py/23-settings.py#L120)
- [queue_selection](src/py/23-settings.py#L126)

### [24-drag-drop](src/py/24-drag-drop.py)

- [drag_kind](src/py/24-drag-drop.py#L1)
- [quick_drag_enabled](src/py/24-drag-drop.py#L16)
- [drag_label](src/py/24-drag-drop.py#L21)
- [drag_entries](src/py/24-drag-drop.py#L25)
- [entry_dialog](src/py/24-drag-drop.py#L58)
- [drop_standard](src/py/24-drag-drop.py#L128)
- [drop_to_folder](src/py/24-drag-drop.py#L178)
- [selected_hole](src/py/24-drag-drop.py#L192)
- [insert_picked](src/py/24-drag-drop.py#L198)
- [insert_family](src/py/24-drag-drop.py#L214)
- [insert_size](src/py/24-drag-drop.py#L237)
- [quick_size_dialog](src/py/24-drag-drop.py#L244)

### [25-run](src/py/25-run.py)

- [insert_on_enter](src/py/25-run.py#L1)
- [import_dropped](src/py/25-run.py#L11)

## Сопутствующие модули

- [appearance.py](appearance.py)
- [catalog_drag.py](catalog_drag.py)
- [component_names.py](component_names.py)
- [dimension_layout.py](dimension_layout.py)
- [export_excel.py](export_excel.py)
- [fasteners.py](fasteners.py)
- [file_drop.py](file_drop.py)
- [folder_drop.py](folder_drop.py)
- [folder_placement.py](folder_placement.py)
- [gallery.py](gallery.py)
- [hardware_preview.py](hardware_preview.py)
- [hole_size.py](hole_size.py)
- [kompas_drop.py](kompas_drop.py)
- [kompas_link.py](kompas_link.py)
- [library.py](library.py)
- [local_settings.py](local_settings.py)
- [manager_link.py](manager_link.py)
- [manager_ui.py](manager_ui.py)
- [material_catalog.py](material_catalog.py)
- [material_rtf.py](material_rtf.py)
- [material_structure.py](material_structure.py)
- [material_tree.py](material_tree.py)
- [materials.py](materials.py)
- [model_mass.py](model_mass.py)
- [notes.py](notes.py)
- [part_view_canvas.py](part_view_canvas.py)
- [part_views.py](part_views.py)
- [personal.py](personal.py)
- [personal_dialog.py](personal_dialog.py)
- [popup.py](popup.py)
- [preview_cache.py](preview_cache.py)
- [project_files.py](project_files.py)
- [screw_preview.py](screw_preview.py)
- [search_focus.py](search_focus.py)
- [seat.py](seat.py)
- [settings_dialog.py](settings_dialog.py)
- [standard_captions.py](standard_captions.py)
- [tooltip.py](tooltip.py)
- [tree_preferences.py](tree_preferences.py)
- [tree_scroll.py](tree_scroll.py)
- [viewport.py](viewport.py)

## Окно на HTML

Точка входа — `web/web_app.py` (`run-html.cmd`). Что перенесено — [ПЕРЕНОС.md](web/ПЕРЕНОС.md).

- [web_app.py](web/web_app.py) — Менеджер крепежа ОКБСП с окном на HTML.
- [web_ask.py](web/web_ask.py) — Окна у курсора: размер винта и выбор исполнения.
- [web_data.py](web/web_data.py) — Каталог, подписи, подсказки и личные настройки для страницы. КОМПАС здесь не нужен.
- [web_desktop.py](web/web_desktop.py) — Всё, что страница не умеет сама: окно Edge, перетаскивание наружу, выбор файлов, тема.
- [web_host.py](web/web_host.py) — Окно программы и сервер для него. Базы крепежа здесь нет: окно открывается и без неё.
- [web_kompas.py](web/web_kompas.py) — Команды КОМПАСа для страницы. Все выполняются в одном потоке, по очереди.
- [web_materials.py](web/web_materials.py) — Общая база материалов для страницы: дерево, поиск и правка записей.
- [web_offline.py](web/web_offline.py) — Окно, когда базы крепежа нет: сказать об этом и дать выбрать папку.
- [web_svg.py](web/web_svg.py) — Холст, который вместо окна пишет SVG.
- [cards.js](web/page/cards.js) — Карточки каталога. Карточка строится один раз, при смене размера меняются только нужные части.
- [catalog.js](web/page/catalog.js) — Каталог: вкладки, дерево, поиск, порядок и цвета. Состояние вкладок хранится в прежнем виде.
- [core.js](web/page/core.js) — Общее: запросы к Python, сообщения, меню, подсказки, окна.
- [dialogs.js](web/page/dialogs.js) — Окна поверх страницы.
- [index.html](web/page/index.html)
- [main.js](web/page/main.js) — Запуск, слежение за общей базой, клавиши.
- [materials.js](web/page/materials.js) — База материалов: 20 тысяч записей. Страница держит только названия, подробности спрашивает.
- [offline.html](web/page/offline.html)
- [offline.js](web/page/offline.js) — Базы крепежа нет: окно всё равно открыто, объясняет причину и даёт выбрать папку.
- [pick.js](web/page/pick.js) — Подбор по параметрам. Фильтры хранятся теми же словами, что у прежнего окна.
- [settings.js](web/page/settings.js) — Тема, масштаб, лампочки и окно настроек.
- [sound.js](web/page/sound.js) — Щелчок барабанов. Файл кладёт человек, папка открывается из настроек.
- [style.css](web/page/style.css)
- [tree.js](web/page/tree.js) — Дерево рисует только видимые строки: 20 тысяч материалов листаются так же, как 40 папок.
