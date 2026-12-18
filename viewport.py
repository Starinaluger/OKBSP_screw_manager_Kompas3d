"""Fit the schematic's drawing coordinates to a Tk canvas."""


def clear(canvas):
    if hasattr(canvas,'preview_redraw'):
        canvas.preview_redraw=None
    canvas.delete('all')


def layout(canvas,px,font,redraw):
    if not hasattr(canvas,'preview_redraw'):
        def resize(event):
            if canvas.preview_redraw:
                canvas.preview_redraw()
        canvas.bind('<Configure>',resize,add='+')
    canvas.preview_redraw=redraw
    canvas.delete('all')
    width=canvas.winfo_width()
    height=canvas.winfo_height()
    if width<=1 or height<=1:
        width,height=canvas.winfo_reqwidth(),canvas.winfo_reqheight()
    scale=min((width-2)/470,(height-2)/164,px(127)/100)
    if getattr(canvas,'thumbnail',False):
        scale=min((width-6)/470,(height-4)/126,px(110)/100)
    offsets=((width-470*scale)/2,(height-164*scale)/2)

    def coords(values):
        return [offsets[i%2]+value*scale for i,value in enumerate(values)]

    def pixels(value):
        return max(1,round(value*scale))

    def drawing_font(value,bold=False):
        chosen=font(value,bold)
        if hasattr(chosen,'cget'):
            return chosen.cget('family'),-pixels(value),chosen.cget('weight'),chosen.cget('slant')
        family,_,weight=chosen
        return family,-pixels(value),weight

    return coords,pixels,drawing_font
