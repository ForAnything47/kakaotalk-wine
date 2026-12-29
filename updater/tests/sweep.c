#define COBJMACROS
#define INITGUID
#include <windows.h>
#include <dwrite_3.h>
__declspec(dllimport) int __cdecl printf(const char*,...);
#define CHECK(x) do { if(!(x)) { printf("FAIL line %d gid %u\n",__LINE__,gid); ExitProcess(1); } }while(0)
#define PNG DWRITE_GLYPH_IMAGE_FORMATS_PNG
void start(void)
{
    IDWriteFactory4 *factory;
    IDWriteFontCollection *collection;
    IDWriteFontFamily *family;
    IDWriteFont *font;
    IDWriteFontFace *face;
    IDWriteFontFace4 *f4;
    UINT idx=0, count, images=0;
    UINT16 gid=0, glyphs[2];
    BOOL found=FALSE;
    UINT32 cps[2]={0x1f44d,0x1f979};
    DWRITE_GLYPH_RUN run={0};
    D2D1_POINT_2F origin={3,7};
    IDWriteColorGlyphRunEnumerator1 *layers;
    DWRITE_COLOR_GLYPH_RUN1 const *layer;
    CHECK(SUCCEEDED(DWriteCreateFactory(DWRITE_FACTORY_TYPE_SHARED,&IID_IDWriteFactory4,(IUnknown**)&factory)));
    CHECK(SUCCEEDED(IDWriteFactory_GetSystemFontCollection((IDWriteFactory*)factory,&collection,FALSE)));
    CHECK(SUCCEEDED(IDWriteFontCollection_FindFamilyName(collection,L"Noto Color Emoji",&idx,&found)) && found);
    CHECK(SUCCEEDED(IDWriteFontCollection_GetFontFamily(collection,idx,&family)));
    CHECK(SUCCEEDED(IDWriteFontFamily_GetFirstMatchingFont(family,DWRITE_FONT_WEIGHT_NORMAL,DWRITE_FONT_STRETCH_NORMAL,DWRITE_FONT_STYLE_NORMAL,&font)));
    CHECK(SUCCEEDED(IDWriteFont_CreateFontFace(font,&face)));
    CHECK(SUCCEEDED(IDWriteFontFace_QueryInterface(face,&IID_IDWriteFontFace4,(void**)&f4)));
    CHECK(IDWriteFontFace4_IsColorFont(f4) && IDWriteFontFace4_GetGlyphImageFormats(f4)==PNG);
    count=IDWriteFontFace_GetGlyphCount(face);
    for(gid=0;gid<count;gid++)
    {
        DWRITE_GLYPH_METRICS m, m2;
        DWRITE_GLYPH_IMAGE_FORMATS formats;
        DWRITE_GLYPH_IMAGE_DATA d;
        void *ctx=NULL;
        INT32 advance;
        UINT hash=2166136261u;
        CHECK(SUCCEEDED(IDWriteFontFace_GetDesignGlyphMetrics(face,&gid,1,&m,FALSE)));
        CHECK(SUCCEEDED(IDWriteFontFace_GetDesignGlyphMetrics(face,&gid,1,&m2,FALSE)));
        CHECK(SUCCEEDED(IDWriteFontFace4_GetDesignGlyphAdvances(f4,1,&gid,&advance,FALSE)));
        CHECK(m.advanceWidth==m2.advanceWidth && m.advanceWidth==advance);
        CHECK(SUCCEEDED(IDWriteFontFace4_GetGlyphImageFormats_1(f4,gid,12,200,&formats)));
        CHECK(SUCCEEDED(IDWriteFontFace4_GetGlyphImageData(f4,gid,21,PNG,&d,&ctx)));
        if(d.imageData) {
            CHECK(formats==PNG && d.pixelSize.width && d.pixelSize.height && d.pixelsPerEm && d.imageDataSize>32);
            for(UINT j=0;j<d.imageDataSize;j++) hash=(hash^((const BYTE*)d.imageData)[j])*16777619u;
            images++;
            IDWriteFontFace4_ReleaseGlyphImageData(f4,ctx);
        } else CHECK(!d.imageDataSize && !formats && !ctx);
        printf("%u %d %u %u %u %u %08x\n",gid,advance,d.pixelsPerEm,d.pixelSize.width,d.pixelSize.height,d.imageDataSize,hash);
    }
    CHECK(SUCCEEDED(IDWriteFontFace_GetGlyphIndices(face,cps,2,glyphs)));
    run.fontFace=face; run.fontEmSize=21; run.glyphCount=2; run.glyphIndices=glyphs;
    CHECK(SUCCEEDED(IDWriteFactory4_TranslateColorGlyphRun(factory,origin,&run,NULL,PNG|DWRITE_GLYPH_IMAGE_FORMATS_TRUETYPE,DWRITE_MEASURING_MODE_NATURAL,NULL,0,&layers)));
    glyphs[0]=glyphs[1]=0;
    CHECK(SUCCEEDED(IDWriteColorGlyphRunEnumerator1_MoveNext(layers,&found)) && found);
    CHECK(SUCCEEDED(IDWriteColorGlyphRunEnumerator1_GetCurrentRun(layers,&layer)));
    CHECK(layer->glyphImageFormat==PNG && layer->glyphRun.glyphCount==2 && layer->glyphRun.glyphIndices[0] && layer->glyphRun.glyphIndices[1]);
    CHECK(layer->baselineOriginX==3 && layer->baselineOriginY==7 && layer->glyphRun.glyphAdvances[0]>0);
    CHECK(SUCCEEDED(IDWriteColorGlyphRunEnumerator1_MoveNext(layers,&found)) && !found);
    IDWriteColorGlyphRunEnumerator1_Release(layers);
    printf("OK %u glyphs, %u images\n",count,images);
    IDWriteFontFace4_Release(f4); IDWriteFontFace_Release(face);
    IDWriteFont_Release(font); IDWriteFontFamily_Release(family);
    IDWriteFontCollection_Release(collection); IDWriteFactory4_Release(factory);
    ExitProcess(0);
}
