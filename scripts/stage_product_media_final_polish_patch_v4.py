from pathlib import Path

TARGET = Path('webapp/js/seller-workspace-products.js')
text = TARGET.read_text(encoding='utf-8')


def replace_once(old: str, new: str, label: str) -> None:
    global text
    count = text.count(old)
    if count != 1:
        raise SystemExit(f'{label}: expected exactly one match, found {count}')
    text = text.replace(old, new, 1)


replace_once(
"""function ensureCoverSelection(colors) {
    if (!editorState) return null;
    const items = currentPhotoItems(colors);
    let cover = items.find(item => item && item.key === editorState.coverKey) || null;
    if (!cover) {
        cover = items[0] || null;
        editorState.coverKey = cover ? cover.key : '';
    }
    return cover;
}
""",
"""function ensureCoverSelection(colors) {
    if (!editorState) return null;
    const items = currentPhotoItems(colors);
    let cover = items.find(item => item && item.key === editorState.coverKey) || null;
    if (cover) return cover;
    if (editorState.coverKey) {
        editorState.coverKey = '';
        editorState.coverNeedsExplicitSelection = true;
        return null;
    }
    if (editorState.coverNeedsExplicitSelection) return null;
    cover = items[0] || null;
    editorState.coverKey = cover ? cover.key : '';
    return cover;
}
""",
'ensureCoverSelection',
)

replace_once(
"""        const item = ensureCoverSelection(currentEditorColors());
        const source = photoViewUrl(item);
""",
"""        const item = coverPhotoItem(currentEditorColors());
        const source = photoViewUrl(item);
""",
'renderCoverPreview',
)

replace_once(
"""    editorState.coverKey = item.key;
    renderMedia();
""",
"""    editorState.coverKey = item.key;
    editorState.coverNeedsExplicitSelection = false;
    renderMedia();
""",
'makeCover',
)

replace_once(
"""    if (editorState && editorState.coverKey === key) editorState.coverKey = '';
    releaseLocalPhotoUrls(item);
    ensureCoverSelection(currentEditorColors());
""",
"""    if (editorState && editorState.coverKey === key) {
        editorState.coverKey = '';
        editorState.coverNeedsExplicitSelection = true;
    }
    releaseLocalPhotoUrls(item);
    ensureCoverSelection(currentEditorColors());
""",
'removePhoto',
)

replace_once(
"""        const coverItem = ensureCoverSelection(currentEditorColors());
        if (!coverItem) {
            sectionTone(editorFields.mediaSection, 'Добавьте фото и выберите обложку.', 'error');
""",
"""        const coverItem = coverPhotoItem(currentEditorColors());
        if (!coverItem) {
            sectionTone(editorFields.mediaSection, 'Выберите обложку товара.', 'error');
""",
'aiDescription',
)

replace_once(
"""        const colors = currentEditorColors();
        const cover = ensureCoverSelection(colors);
        if (!cover) {
            throw validationError('Добавьте хотя бы одно фото товара', editorFields.mediaSection, editorFields.photoButton);
        }
""",
"""        const colors = currentEditorColors();
        const mediaItems = currentPhotoItems(colors);
        if (!mediaItems.length) {
            throw validationError('Добавьте хотя бы одно фото товара', editorFields.mediaSection, editorFields.photoButton);
        }
        const cover = coverPhotoItem(colors);
        if (!cover) {
            throw validationError('Выберите обложку товара', editorFields.mediaSection, editorFields.photoButton);
        }
""",
'validateForm',
)

replace_once(
"""        const coverItem = ensureCoverSelection(colors);
        const coverUrl = safeImage(coverItem && coverItem.url);
""",
"""        const coverItem = coverPhotoItem(colors);
        const coverUrl = safeImage(coverItem && coverItem.url);
""",
'saveProduct cover',
)

replace_once(
"""        coverKey: coverItem ? coverItem.key : '',
        activeMediaScope: '',
""",
"""        coverKey: coverItem ? coverItem.key : '',
        coverNeedsExplicitSelection: false,
        activeMediaScope: '',
""",
'editor state cover flag',
)

replace_once(
"""    const BUILD = '16.2I.5';
""",
"""    const BUILD = '16.2I.6';
""",
'build version',
)

TARGET.write_text(text, encoding='utf-8')
print('PRODUCT_MEDIA_FINAL_POLISH_PATCH_V4_OK')
