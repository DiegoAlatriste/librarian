from publisher.transformers import *


class TestTransformers:

    def test_add_headers(self):
        transformer = AddHeaders(None)
        output = '<?xml version="1.0" encoding="utf-8"?>\n'
        output += '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.1//EN" "http://www.w3.org/TR/xhtml11/DTD/xhtml11.dtd">\n'
        html = transformer.transform("")
        assert html == output

    def test_remove_element_base(self):
        transformer = RemoveElement({'tag': 'base'})
        html = '<head><base href="https://nubereader.odilotk.es/nubereader/component/OEBPS/Text/0001_0000.htm"></head>'
        output = transformer.transform(html)
        assert output == '<head></head>'

    def test_remove_element_script(self):
        transformer = RemoveElement({'tag': 'script'})
        html = '<head><script type="text/javascript">(function c(){navigator.epubReadingSystem=window.parent.navigator.epubReadingSystem})()</script></head>'
        output = transformer.transform(html)
        assert output == '<head></head>'

    def test_remove_element_multiline_style(self):
        transformer = RemoveElementMultiLine({'tag': 'style'})
        html = """<head><style data-readium="true">audio[controls] { width: revert; height: revert; }</style><title>Trafalgar</title><style data-readium="true" id="readium-scroll-snapper-style">
        * {
            scrollbar-width: none; /* for Firefox */
        }
        
        body::-webkit-scrollbar {
            display: none; /* for Chrome, Safari, and Opera */
        }
        </style></head>"""
        output = transformer.transform(html)
        assert output == '<head><title>Trafalgar</title></head>'

    def test_remove_element_meta(self):
        transformer = RemoveElement({'tag': 'meta'})
        html = '<head><meta http-equiv="Content-Security-Policy" content="default-src blob:; script-src blob: https://license.colibrio.com; object-src blob: data: \'self\'; frame-src blob: data: \'self\'; style-src blob: data: \'unsafe-inline\' \'self\'; media-src blob: data: android-webview-video-poster: \'self\'; font-src blob: data: \'self\'; img-src blob: data: \'self\';" /><meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, minimum-scale=1.0, user-scalable=no" /></head>'
        output = transformer.transform(html)
        assert output == '<head></head>'

    def test_remove_attribute_from_element_style_html(self):
        transformer = RemoveAttributeFromElement({'tag': 'html', 'attribute': 'style'})
        html = '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:xlink="http://www.w3.org/1999/xlink" style="height: 861px; position: relative; margin: 0px; padding: 0px; column-gap: 100px; font-size: 100%; min-height: 861px; max-height: 861px; border: 0px none; width: 1500px; columns: auto 2; column-fill: auto; left: 0px; top: 0px;">'
        output = transformer.transform(html)
        assert output == '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:xlink="http://www.w3.org/1999/xlink" >'

    def test_remove_attribute_from_element_style_body(self):
        transformer = RemoveAttributeFromElement({'tag': 'body', 'attribute': 'style'})
        html = '<body style="position: relative; margin: 0px; padding: 0px;">'
        output = transformer.transform(html)
        assert output == '<body >'

    def test_remove_attribute_from_element_a_colibri(self):
        transformer = RemoveAttributeFromElement({'tag': 'a', 'attribute': 'data-colibrio-anchor-target'})
        html = '<a href="portadilla.htm" data-colibrio-anchor-target="internal">Insolación</a>'
        output = transformer.transform(html)
        assert output == '<a href="portadilla.htm" >Insolación</a>'

    def test_fix_path_link_href(self):
        transformer = FixPath({'tag': 'link', 'attribute': 'href', 'folder': 'Styles'})
        html = '<link href="css/salamandra.css" rel="stylesheet" type="text/css" />'
        output = transformer.transform(html)
        assert output == '<link href="../Styles/salamandra.css" rel="stylesheet" type="text/css" />'

    def test_fix_path_link_href_ignored(self):
        transformer = FixPath({'tag': 'link', 'attribute': 'href', 'folder': 'Styles'})
        html = '<link rel="stylesheet" type="text/css" href="../Styles/coverstyle.css" />'
        output = transformer.transform(html)
        assert output == '<link rel="stylesheet" type="text/css" href="../Styles/coverstyle.css" />'

    def test_fix_path_image_src(self):
        transformer = FixPath({'tag': 'img', 'attribute': 'src', 'folder': 'Images'})
        html = '<img src="images/image_extract1_3.jpg" alt="" />'
        output = transformer.transform(html)
        assert output == '<img src="../Images/image_extract1_3.jpg" alt="" />'

    def test_fix_path_image_src_ignored(self):
        transformer = FixPath({'tag': 'img', 'attribute': 'src', 'folder': 'Images'})
        html = '<img src="../Images/image_extract1_3.jpg" alt="" />'
        output = transformer.transform(html)
        assert output == '<img src="../Images/image_extract1_3.jpg" alt="" />'

    def test_change_path_link_href(self):
        transformer = ChangePath({'tag': 'link', 'attribute': 'href',
                                  'resource_dict': {'c4800999-9817-456e-af8e-ca2f2bdddc55': 'Styles/mystyle.css'},
                                  'reader_url': 'https://reader.cantook.com'})
        html = '<link href="blob:https://reader.cantook.com/c4800999-9817-456e-af8e-ca2f2bdddc55" rel="stylesheet" />'
        output = transformer.transform(html)
        assert output == '<link href="../Styles/mystyle.css" rel="stylesheet" />'

    def test_change_path_img_src(self):
        transformer = ChangePath({'tag': 'img', 'attribute': 'src',
                                  'resource_dict': {'4e294b1d-9df8-40d3-a1fe-ab912c346ffe': 'Images/autor.jpg'},
                                  'reader_url': 'https://reader.cantook.com'})
        html = '<img alt="MARIANO SIGMAN" src="blob:https://reader.cantook.com/4e294b1d-9df8-40d3-a1fe-ab912c346ffe" />'
        output = transformer.transform(html)
        assert output == '<img alt="MARIANO SIGMAN" src="../Images/autor.jpg" />'

    def test_change_path_image_href(self):
        transformer = ChangePath({'tag': 'image', 'attribute': 'href',
                                  'resource_dict': {'4e294b1d-9df8-40d3-a1fe-ab912c346ffe': 'Images/autor.jpg'},
                                  'reader_url': 'https://reader.cantook.com'})
        html = '<image height="860" width="582" href="blob:https://reader.cantook.com/4e294b1d-9df8-40d3-a1fe-ab912c346ffe"></image>'
        output = transformer.transform(html)
        assert output == '<image height="860" width="582" href="../Images/autor.jpg"></image>'

    def test_remove_selections(self):
        transformer = RemoveSelections(None)
        html = '<div dir="ltr" class="resize-sensor" style="position: absolute; inset: -10px 0px 0px -10px; overflow: hidden; z-index: -1; visibility: hidden;"><div class="resize-sensor-expand" style="position: absolute; left: -10px; top: -10px; right: 0; bottom: 0; overflow: hidden; z-index: -1; visibility: hidden;"><div style="position: absolute; left: 0px; top: 0px; transition: all 0s ease 0s; width: 100000px; height: 100000px;" class="resize-sensor-inner"></div></div><div class="resize-sensor-shrink" style="position: absolute; left: -10px; top: -10px; right: 0; bottom: 0; overflow: hidden; z-index: -1; visibility: hidden;"><div style="position: absolute; left: 0; top: 0; transition: 0s; width: 200%; height: 200%" class="resize-sensor-inner"></div></div></div>'
        output = transformer.transform(html)
        assert output == ''

    def test_change_notes(self):
        transformer = ChangeNotes({'folder': 'Text'})
        html = '<a class="footnote-link" href="/nubereader/file/E0344/00119010/OEBPS/Text/../Text/notas.html#footnote-130233-10" id="footnote-130233-10-backlink" data-original-font-size="9" data-original-line-height="11" style="font-size: 9px; line-height: 11px;">10</a>'
        output = transformer.transform(html)
        assert output == '<a class="footnote-link" href="../Text/notas.html#footnote-130233-10" id="footnote-130233-10-backlink" data-original-font-size="9" data-original-line-height="11" style="font-size: 9px; line-height: 11px;">10</a>'

    def test_change_notes_linking_within_page(self):
        transformer = ChangeNotes({'folder': 'Text'})
        html = '<a id="footnote-21450-2-backlink" class="footnote-link" href="/nubereader/file/E0344/00151944/OEBPS/#footnote-21450-2" data-original-font-size="12" style="font-size: 12px;">2</a>'
        output = transformer.transform(html)
        assert output == '<a id="footnote-21450-2-backlink" class="footnote-link" href="#footnote-21450-2" data-original-font-size="12" style="font-size: 12px;">2</a>'

    def test_change_links(self):
        transformer = ChangeLinks({'folder': 'Text'})
        html = '<a href="/nubereader/file/E0344/00119010/OEBPS/Text/../Text/genio%20mates_0001.html#toc_marker-4" data-original-font-size="14" data-original-line-height="18" style="font-size: 14px; line-height: 18px;">Capítulo uno. El entorno de la enseñanza de las matemáticas</a>'
        output = transformer.transform(html)
        assert output == '<a href="../Text/genio%20mates_0001.html#toc_marker-4" data-original-font-size="14" data-original-line-height="18" style="font-size: 14px; line-height: 18px;">Capítulo uno. El entorno de la enseñanza de las matemáticas</a>'

    def test_change_links_multiline(self):
        transformer = ChangeLinks({'folder': 'Text'})
        html = """<p class="toc1c" data-original-font-size="14" data-original-line-height="18" style="font-size: 14px; line-height: 18px;"><a href="/nubereader/file/E0344/00118111/OEBPS/Text/../Text/parte1.xhtml" data-original-font-size="14" data-original-line-height="18" style="font-size: 14px; line-height: 18px;"><span class="smallcaps" data-original-font-size="10" data-original-line-height="14" style="font-size: 10px; line-height: 14px;">PRIMERA PARTE</span><br/>
    Barritos de elefantes</a></p>"""
        output = transformer.transform(html)
        output_html = """<p class="toc1c" data-original-font-size="14" data-original-line-height="18" style="font-size: 14px; line-height: 18px;"><a href="../Text/parte1.xhtml" data-original-font-size="14" data-original-line-height="18" style="font-size: 14px; line-height: 18px;"><span class="smallcaps" data-original-font-size="10" data-original-line-height="14" style="font-size: 10px; line-height: 14px;">PRIMERA PARTE</span><br/>
    Barritos de elefantes</a></p>"""
        assert output == output_html

    def test_change_paragraph_notes_or_links(self):
        transformer = ChangeLinks({'folder': 'Text'})
        html = '<p class="noindent" data-original-font-size="14" data-original-line-height="16" style="font-size: 14px; line-height: 16px;">Quiero comenzar abordando la idea de la poética del fútbol. Es una línea de pensamiento que he tomado prestada del escritor y  artista  belga  Jean-Philippe  Toussaint.  En  2006,  Toussaint publicó un breve y lírico panfleto que llevaba por título <em>La melancolía de Zidane</em>, y en 2015 apareció un pequeño compendio de sus piezas dedicadas a la Copa del Mundo.<sup><a href="../Text/notas.htm#destino_EXTASIS_SENSORIAL_0010_0000_6" id="origen9_6" data-original-font-size="12" style="font-size: 12px;">7</a></sup> La cautivadora idea de ese texto es que, en su mutis último del escenario futbolístico, durante la final del Mundial del 9 de julio de 2006, Zidane quedó marcado menos por la tarjeta roja que le mostró el árbitro que por la tarjeta negra de la melancolía. En cualquier caso, considero que el acercamiento general de Toussaint al  fútbol  resulta  decepcionante,  falto  de  detalles  y,  de alguna manera, <em>démodé</em>. La traducción al inglés del <em>Football</em> de Toussaint fue brutalmente masacrada por Simon Kuper, quien afirmó que se trata de uno de los peores libros de fútbol jamás publicados, al nivel del <em>My Defence</em> de Ashley Cole.<sup><a href="/nubereader/file/E0344/00164292/OPS/notas.htm#destino_EXTASIS_SENSORIAL_0010_0000_7" id="origen9_7" data-original-font-size="12" style="font-size: 12px;">8</a></sup> Si tenemos en cuenta la cantidad de libros terribles que se le han dedicado al fútbol, en especial todas esas autobiografías de jugadores escritas  por  negros  literarios,  se  trata  de  una  hazaña  notable. Argumenta Kuper, y estoy de acuerdo con él, que aquello que defiende Toussaint –que el fútbol merece ser tomado en serio por la intelectualidad– es algo que ya ha demostrado plenamente el aumento de textos cada vez más articulados y detallados acerca del mundo del fútbol, por lo menos desde la aparición de <em>Fiebre en las gradas</em> de Nick Hornby en 1992. Toussaint parece ignorar por completo esa evolución. Pienso en publicaciones como <em>FourFourTwo, When Saturday Comes</em> y, más recientemente, la estupenda <em>The Blizzard</em>, que están repletas  de  fascinantes  reflexiones  conceptuales  e  históricas  sobre la naturaleza del fútbol, además de proporcionar un inmenso archivo sobre la sociología más profunda del juego y su cultura.<sup><a href="/nubereader/file/E0344/00164292/OPS/notas.htm#destino_EXTASIS_SENSORIAL_0010_0000_8" id="origen9_8" data-original-font-size="12" style="font-size: 12px;">9</a></sup> Pero Toussaint se esfuerza por articular, y creo que hasta cierto punto lo consigue, un problema básico a la hora de pensar el fútbol: la naturaleza del tiempo. Intentaré explicarme. </p>'
        output = transformer.transform(html)
        assert output == '<p class="noindent" data-original-font-size="14" data-original-line-height="16" style="font-size: 14px; line-height: 16px;">Quiero comenzar abordando la idea de la poética del fútbol. Es una línea de pensamiento que he tomado prestada del escritor y  artista  belga  Jean-Philippe  Toussaint.  En  2006,  Toussaint publicó un breve y lírico panfleto que llevaba por título <em>La melancolía de Zidane</em>, y en 2015 apareció un pequeño compendio de sus piezas dedicadas a la Copa del Mundo.<sup><a href="../Text/notas.htm#destino_EXTASIS_SENSORIAL_0010_0000_6" id="origen9_6" data-original-font-size="12" style="font-size: 12px;">7</a></sup> La cautivadora idea de ese texto es que, en su mutis último del escenario futbolístico, durante la final del Mundial del 9 de julio de 2006, Zidane quedó marcado menos por la tarjeta roja que le mostró el árbitro que por la tarjeta negra de la melancolía. En cualquier caso, considero que el acercamiento general de Toussaint al  fútbol  resulta  decepcionante,  falto  de  detalles  y,  de alguna manera, <em>démodé</em>. La traducción al inglés del <em>Football</em> de Toussaint fue brutalmente masacrada por Simon Kuper, quien afirmó que se trata de uno de los peores libros de fútbol jamás publicados, al nivel del <em>My Defence</em> de Ashley Cole.<sup><a href="../Text/notas.htm#destino_EXTASIS_SENSORIAL_0010_0000_7" id="origen9_7" data-original-font-size="12" style="font-size: 12px;">8</a></sup> Si tenemos en cuenta la cantidad de libros terribles que se le han dedicado al fútbol, en especial todas esas autobiografías de jugadores escritas  por  negros  literarios,  se  trata  de  una  hazaña  notable. Argumenta Kuper, y estoy de acuerdo con él, que aquello que defiende Toussaint –que el fútbol merece ser tomado en serio por la intelectualidad– es algo que ya ha demostrado plenamente el aumento de textos cada vez más articulados y detallados acerca del mundo del fútbol, por lo menos desde la aparición de <em>Fiebre en las gradas</em> de Nick Hornby en 1992. Toussaint parece ignorar por completo esa evolución. Pienso en publicaciones como <em>FourFourTwo, When Saturday Comes</em> y, más recientemente, la estupenda <em>The Blizzard</em>, que están repletas  de  fascinantes  reflexiones  conceptuales  e  históricas  sobre la naturaleza del fútbol, además de proporcionar un inmenso archivo sobre la sociología más profunda del juego y su cultura.<sup><a href="../Text/notas.htm#destino_EXTASIS_SENSORIAL_0010_0000_8" id="origen9_8" data-original-font-size="12" style="font-size: 12px;">9</a></sup> Pero Toussaint se esfuerza por articular, y creo que hasta cierto punto lo consigue, un problema básico a la hora de pensar el fútbol: la naturaleza del tiempo. Intentaré explicarme. </p>'

    def test_remove_element_by_attribute(self):
        transformer = RemoveElementByAttribute({'tag': 'link', 'attribute': 'type', 'value': 'application/vnd.adobe-page-template+xml'})
        html = '<link rel="stylesheet" type="application/vnd.adobe-page-template+xml" href="/nubereader/file/E0344/00164491/OEBPS/Text/../Misc/page-template.xpgt">'
        output = transformer.transform(html)
        assert output == ''

    def test_remove_element_by_attribute_starting_by(self):
        transformer = RemoveElementByAttribute({'tag': 'link', 'attribute': 'href', 'value': 'blob', 'match': 'start'})
        html = '<link data-readium="true" rel="stylesheet" type="text/css" href="blob:https://r.cantook.com/cbb5d948-d77b-4deb-ae9e-1db357e5f3e9" />'
        output = transformer.transform(html)
        assert output == ''

    def test_save_base64_as_bin(self):
        str_base64 = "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"
        file_path = "./sample.png"
        assert not os.path.exists(file_path)
        save_base64_as_bin(str_base64, file_path)
        assert os.path.exists(file_path)
        os.remove(file_path)

    def test_store_base64_png_and_change_path(self):
        transformer = StoreBase64FileAndChangePath({'tag': 'img', 'folder': '..', 'subfolder': 'test'})
        html = '<img class="_idGenObjectAttribute-1" src="data:image/png;base64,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" alt="" style="max-width: 98%; max-height: 98%;">'
        output = transformer.transform(html)
        folder_path = "%s/%s" % (transformer.options['folder'], transformer.options['subfolder'])
        files = os.listdir(folder_path)
        for item in files:
            if item.endswith(".png"):
                assert output == '<img class="_idGenObjectAttribute-1" src="/test/%s">' % item
                break
        # Cleaning
        for item in files:
            if item.endswith(".png"):
                os.remove(os.path.join(folder_path, item))

    def test_store_base64_jpg_and_change_path(self):
        transformer = StoreBase64FileAndChangePath({'tag': 'img', 'folder': '..', 'subfolder': 'test'})
        html = '<img class="_idGenObjectAttribute-3" src="data:image/jpg;base64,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" alt="" style="max-width: 98%; max-height: 98%; height: auto;">'
        output = transformer.transform(html)
        folder_path = "%s/%s" % (transformer.options['folder'], transformer.options['subfolder'])
        files = os.listdir(folder_path)
        for item in files:
            if item.endswith(".png"):
                assert output == '<img class="_idGenObjectAttribute-1" src="/test/%s">' % item
                break
        # Cleaning
        for item in files:
            if item.endswith(".png"):
                os.remove(os.path.join(folder_path, item))

    def test_add_new_lines(self):
        transformer = AddNewLines({'regex': r'(<div\s+id=\"ImageContainer.*?</div>)'})
        html = '<div id="Page" class="PageContainer" style="position:absolute;top:0px;left:0px;width:738px;height:1218px;"><div id="ImageContainer005_00"><img alt="background image" style="position:absolute" src="/nubereader/file/E0344/00444547/OEBPS/images/bg005_00.jpg" width="149" height="944"></div><div id="TextContainer5"><span class="s1 f4 fs2 l0" style="left:8166.75px;bottom:33407.7px;color:rgb(45,40,35);">'
        output = transformer.transform(html)
        assert output == '<div id="Page" class="PageContainer" style="position:absolute;top:0px;left:0px;width:738px;height:1218px;">\n<div id="ImageContainer005_00"><img alt="background image" style="position:absolute" src="/nubereader/file/E0344/00444547/OEBPS/images/bg005_00.jpg" width="149" height="944"></div>\n<div id="TextContainer5"><span class="s1 f4 fs2 l0" style="left:8166.75px;bottom:33407.7px;color:rgb(45,40,35);">'

    def test_change_title_emtpy(self):
        transformer = ChangeElementContent({'tag': 'title', 'content': "Portadilla", 'just_empty': True})
        html = '<title></title>'
        output = transformer.transform(html)
        assert output == '<title>Portadilla</title>'

    def test_change_title_non_emtpy(self):
        transformer = ChangeElementContent({'tag': 'title', 'content': "Portada", 'just_empty': True})
        html = '<title>Portadilla</title>'
        output = transformer.transform(html)
        assert output == '<title>Portadilla</title>'

    def test_change_title_forced_non_emtpy(self):
        transformer = ChangeElementContent({'tag': 'title', 'content': "Portada", 'just_empty': False})
        html = '<title>Portadilla</title>'
        output = transformer.transform(html)
        assert output == '<title>Portada</title>'

    def test_change_title_non_emtpy_with_attributes(self):
        transformer = ChangeElementContent({'tag': 'title', 'content': "Portada", 'just_empty': True})
        html = '<title class="my_title">Portadilla</title>'
        output = transformer.transform(html)
        assert output == '<title class="my_title">Portadilla</title>'

    def test_change_title_forced_non_emtpy_with_attributes(self):
        transformer = ChangeElementContent({'tag': 'title', 'content': "Portada", 'just_empty': False})
        html = '<title class="my_title">Portadilla</title>'
        output = transformer.transform(html)
        assert output == '<title class="my_title">Portada</title>'

    def test_replace_style_one_by_one(self):
        transformer = ReplaceStyles({'styles': ['mystyle.css']})
        html = '<link href="blob:https://reader.cantook.com/c4800999-9817-456e-af8e-ca2f2bdddc55" rel="stylesheet" />'
        output = transformer.transform(html)
        assert output == '<link href="../Styles/mystyle.css" rel="stylesheet" />'

    def test_replace_style_one_by_several(self):
        transformer = ReplaceStyles({'styles': ['mystyle.css', 'global.css']})
        html = '<link href="blob:https://reader.cantook.com/c4800999-9817-456e-af8e-ca2f2bdddc55" rel="stylesheet" />'
        output = transformer.transform(html)
        assert output == '<link href="../Styles/mystyle.css" rel="stylesheet" />\n\t<link href="../Styles/global.css" rel="stylesheet" />'

    def test_replace_style_several_by_one(self):
        transformer = ReplaceStyles({'styles': ['mystyle.css']})
        html = '<link href="blob:https://reader.cantook.com/c4800999-9817-456e-af8e-ca2f2bdddc55" rel="stylesheet" /><link href="blob:https://reader.cantook.com/c4800999-9817-456e-af8e-ca2f2bdddc66" rel="stylesheet" />'
        output = transformer.transform(html)
        assert output == '<link href="../Styles/mystyle.css" rel="stylesheet" />'

    def test_replace_style_several_by_several(self):
        transformer = ReplaceStyles({'styles': ['mystyle.css', 'global.css']})
        html = '<link href="blob:https://reader.cantook.com/c4800999-9817-456e-af8e-ca2f2bdddc55" rel="stylesheet" /><link href="blob:https://reader.cantook.com/c4800999-9817-456e-af8e-ca2f2bdddc66" rel="stylesheet" />'
        output = transformer.transform(html)
        assert output == '<link href="../Styles/mystyle.css" rel="stylesheet" />\n\t<link href="../Styles/global.css" rel="stylesheet" />'
