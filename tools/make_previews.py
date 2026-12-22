"""Builds small WOFF2 preview subsets of the Mongolian editions for the library cards.

The full fonts are 350-420 KB each; the cards only need Latin + Cyrillic, so each preview is
a few tens of KB. Downloads still point at the full fonts in mn-font-editions.

Usage (both repos side by side in D:\\Claude):
    python tools/make_previews.py [name ...]        all editions, or just the named ones (HuninnMN ...)
"""
import sys, pathlib, subprocess

here = pathlib.Path(__file__).resolve().parent.parent
src = here.parent / "mn-font-editions"
out = here / "previews"
out.mkdir(exist_ok=True)

# nine worn-out versions of every letter, picked by contextual alternates: too heavy for a card
LITE = {"BichmelMN"}
FILES = {
    "UnboundedMN": "UnboundedMN[wght].ttf",
    "SofiaSansMN": "SofiaSansMN[wght].ttf",
    "SofiaSansSemiCondensedMN": "SofiaSansSemiCondensedMN[wght].ttf",
    "SofiaSansCondensedMN": "SofiaSansCondensedMN[wght].ttf",
    "SofiaSansExtraCondensedMN": "SofiaSansExtraCondensedMN[wght].ttf",
    "YanoneKaffeesatzMN": "YanoneKaffeesatzMN[wght].ttf",
    "JuraMN": "JuraMN[wght].ttf",
    "AlumniSansMN": "AlumniSansMN[wght].ttf",
    "AlumniSansSCMN": "AlumniSansSCMN[wght].ttf",
    "AlumniSansPinstripeMN": "AlumniSansPinstripeMN-Regular.ttf",
    "WixMadeforTextMN": "WixMadeforTextMN[wght].ttf",
    "WixMadeforDisplayMN": "WixMadeforDisplayMN[wght].ttf",
    "MurechoMN": "MurechoMN[wght].ttf",
    "MartianMonoMN": "MartianMonoMN[wdth,wght].ttf",
    "BonaNovaMN": "BonaNovaMN-Regular.ttf",
    "BonaNovaSCMN": "BonaNovaSCMN-Regular.ttf",
    "OrangerieMN": "OrangerieMN-Regular.ttf",
    "JostMN": "JostMN[wght].ttf",
    "TuulOneMN": "TuulOneMN-Regular.ttf",
    "AltoSansMN": "AltoSansMN-Regular.ttf",
    "DelaGothicOneMN": "DelaGothicOneMN-Regular.ttf",
    "GidoleMN": "GidoleMN-Regular.ttf",
    "ElMessiriMN": "ElMessiriMN[wght].ttf",
    "PlainOneMN": "PlainOneMN-Regular.ttf",
    "SelengeSansMN": "SelengeSansMN-Regular.ttf",
    "KhureeOneMN": "KhureeOneMN-Regular.ttf",
    "TrainOneMN": "TrainOneMN-Regular.ttf",
    "ReggaeOneMN": "ReggaeOneMN-Regular.ttf",
    "BogdDisplayMN": "BogdDisplayMN-Regular.ttf",
    "RubikMonoOneMN": "RubikMonoOneMN-Regular.ttf",
    "SeymourOneMN": "SeymourOneMN-Regular.ttf",
    "UdurOneMN": "UdurOneMN-Regular.ttf",
    "PixelifySansMN": "PixelifySansMN-Regular.ttf",
    "DotGothic16MN": "DotGothic16MN-Regular.ttf",
    "PoiretOneMN": "PoiretOneMN-Regular.ttf",
    "StickMN": "StickMN-Regular.ttf",
    "HachiMaruPopMN": "HachiMaruPopMN-Regular.ttf",
    "YujiBokuMN": "YujiBokuMN-Regular.ttf",
    "ComforterBrushMN": "ComforterBrushMN-Regular.ttf",
    "BichigScriptMN": "BichigScriptMN-Regular.ttf",
    "PattayaMN": "PattayaMN-Regular.ttf",
    "DogshinMN": "DogshinMN-Regular.ttf",
    "AmaticSCMN": "AmaticSCMN-Regular.ttf",
    "KherlenSlabMN": "KherlenSlabMN-Regular.ttf",
    "BellotaMN": "BellotaMN-Regular.ttf",
    "KaiseiDecolMN": "KaiseiDecolMN-Regular.ttf",
    "UlaanOneMN": "UlaanOneMN-Regular.ttf",
    "KhojimMN": "KhojimMN-Regular.ttf",
    "KharankhuiMN": "KharankhuiMN-Regular.ttf",
    "MogoiMN": "MogoiMN-Regular.ttf",
    "ShivneeMN": "ShivneeMN-Regular.ttf",
    "SinistreMN": "SinistreMN-Regular.ttf",
    "AVAMN": "AVAMN-Regular.ttf",
    "ShugamMN": "ShugamMN-Regular.ttf",
    "YomogiMN": "YomogiMN-Regular.ttf",
    "KhurtsMN": "KhurtsMN-Regular.ttf",
    "BaatarMN": "BaatarMN-Regular.ttf",
    "TriodPostnajaMN": "TriodPostnajaMN-Regular.ttf",
    "NariinMN": "NariinMN-Regular.ttf",
    "CramatenMN": "CramatenMN-Regular.ttf",
    "ErdeneMN": "ErdeneMN-Regular.ttf",
    "WDXLLubrifontMN": "WDXLLubrifontMN-Regular.ttf",
    "SalkhiMN": "SalkhiMN-Regular.ttf",
    "IneemsegSansMN": "IneemsegSansMN-Regular.ttf",
    "Galmuri11MN": "Galmuri11MN-Regular.ttf",
    "Galmuri9MN": "Galmuri9MN-Regular.ttf",
    "YujiMaiMN": "YujiMaiMN-Regular.ttf",
    "YujiSyukuMN": "YujiSyukuMN-Regular.ttf",
    "ZenAntiqueMN": "ZenAntiqueMN-Regular.ttf",
    "ZenAntiqueSoftMN": "ZenAntiqueSoftMN-Regular.ttf",
    "ZenKurenaidoMN": "ZenKurenaidoMN-Regular.ttf",
    "KleeOneMN": "KleeOneMN-Regular.ttf",
    "NeuchaMN": "NeuchaMN-Regular.ttf",
    "KiwiMaruMN": "KiwiMaruMN-Regular.ttf",
    "ComforterMN": "ComforterMN-Regular.ttf",
    "KJV1611MN": "KJV1611MN-Regular.ttf",
    "LisalaGrandeMN": "LisalaGrandeMN-Regular.ttf",
    "CrosspathHandMN": "CrosspathHandMN-Regular.ttf",
    "TemdeglelMN": "TemdeglelMN-Regular.ttf",
    "ZakhiaMN": "ZakhiaMN-Regular.ttf",
    "GreatVibesMN": "GreatVibesMN-Regular.ttf",
    "ComicReliefMN": "ComicReliefMN-Regular.ttf",
    "IansuiMN": "IansuiMN-Regular.ttf",
    "BichmelMN": "BichmelMN-Regular.ttf",
    "ZuragMN": "ZuragMN-Regular.ttf",
    "TsegenMN": "TsegenMN-Regular.ttf",
    "PixCyrillicMN": "PixCyrillicMN-Regular.ttf",
    "SelyodkaMN": "SelyodkaMN-Regular.ttf",
    "TalstMN": "TalstMN-Regular.ttf",
    "GranMN": "GranMN-Regular.ttf",
    "TovchMN": "TovchMN-Regular.ttf",
    "CoddyRoundMN": "CoddyRoundMN-Regular.ttf",
    "ShalymenovBlockMN": "ShalymenovBlockMN-Regular.ttf",
    "BananaBrickMN": "BananaBrickMN-Regular.ttf",
    "BoxfontRoundMN": "BoxfontRoundMN-Regular.ttf",
    "MeloTypeMN": "MeloTypeMN-Regular.ttf",
    "NambliMN": "NambliMN-Regular.ttf",
    "BarilgaMN": "BarilgaMN-Regular.ttf",
    "ZenMaruGothicMN": "ZenMaruGothicMN-Regular.ttf",
    "RocknRollOneMN": "RocknRollOneMN-Regular.ttf",
    "KhosgarMN": "KhosgarMN-Regular.ttf",
    "ShafarikMN": "ShafarikMN-Regular.ttf",
    "NimgenMN": "NimgenMN-Regular.ttf",
    "KhaanMN": "KhaanMN-Regular.ttf",
    "LapidarEwalleeMN": "LapidarEwalleeMN-Regular.ttf",
    "BedsteadMN": "BedsteadMN-Regular.ttf",
    "SynthaxMN": "SynthaxMN-Regular.ttf",
    "FSDPixelMN": "FSDPixelMN-Regular.ttf",
    "BonePixelMN": "BonePixelMN-Regular.ttf",
    "MondealyMN": "MondealyMN-Regular.ttf",
    "PutnikMN": "PutnikMN-Regular.ttf",
    "IndictionMN": "IndictionMN-Regular.ttf",
    "TriodionMN": "TriodionMN-Regular.ttf",
    "PochaevskMN": "PochaevskMN-Regular.ttf",
    "MonomakhMN": "MonomakhMN-Regular.ttf",
    "KhatanMN": "KhatanMN-Regular.ttf",
    "SplavMN": "SplavMN-Regular.ttf",
    "DevterMN": "DevterMN-Regular.ttf",
    "KaiseiTokuminMN": "KaiseiTokuminMN-Regular.ttf",
    "HinaMinchoMN": "HinaMinchoMN-Regular.ttf",
    "HuninnMN": "HuninnMN-Regular.ttf",
    "UrSansMN": "UrSansMN-Regular.ttf",
    "EmineMN": "EmineMN-Regular.ttf",
    "AlloMN": "AlloMN-Regular.ttf",
    "RampartOneMN": "RampartOneMN-Regular.ttf",
    "AlumniCollegiateMN": "AlumniCollegiateMN-Regular.ttf",
    "BebasNeueMN": "BebasNeueMN-Regular.ttf",
    "MashinkaBambinoMN": "MashinkaBambinoMN-Regular.ttf",
    "MashinkaBlickMN": "MashinkaBlickMN-Regular.ttf",
    "MashinkaGSMN": "MashinkaGSMN-Regular.ttf",
    "MashinkaMoskvaMN": "MashinkaMoskvaMN-Regular.ttf",
    "TamgaMN": "TamgaMN-Regular.ttf",
    "VertogradMN": "VertogradMN-Regular.ttf",
    "OglavieMN": "OglavieMN-Regular.ttf",
    "CathismaMN": "CathismaMN-Regular.ttf",
    "FedorovskMN": "FedorovskMN-Regular.ttf",
    "MenaionMN": "MenaionMN-Regular.ttf",
    "ZenOldMinchoMN": "ZenOldMinchoMN-Regular.ttf",
    "ZenKakuGothicMN": "ZenKakuGothicMN-Regular.ttf",
    "KosugiMaruMN": "KosugiMaruMN-Regular.ttf",
    "BIZUDPMinchoMN": "BIZUDPMinchoMN-Regular.ttf",
    "UoqMunThenKhungMN": "UoqMunThenKhungMN-Regular.ttf",
    "SawarabiGothicMN": "SawarabiGothicMN-Regular.ttf",
    "ZuulunMN": "ZuulunMN-Regular.ttf",
    "MaruMinyaMN": "MaruMinyaMN-Regular.ttf",
    "Cubic11MN": "Cubic11MN-Regular.ttf",
    "CatseyeMN": "CatseyeMN-Regular.ttf",
    "UrgunMN": "UrgunMN-Regular.ttf",
    "BellotaTextMN": "BellotaTextMN-Regular.ttf",
    "LiterMN": "LiterMN-Regular.ttf",
    "NerguiiMN": "NerguiiMN-Regular.ttf",
    "GranaPadanoMN": "GranaPadanoMN-Regular.ttf",
    "ToirogMN": "ToirogMN-Regular.ttf",
    "ShineMN": "ShineMN-Regular.ttf",
    "NomMN": "NomMN-Regular.ttf",
    "GerelMN": "GerelMN-Regular.ttf",
    "OinMN": "OinMN-Regular.ttf",
    "SudoMN": "SudoMN-Regular.ttf",
    "LCD14MN": "LCD14MN-Regular.ttf",
    "AcathistMN": "AcathistMN-Regular.ttf",
    "BoutiqueBitmap9x9MN": "BoutiqueBitmap9x9MN-Regular.ttf",
    "BoutiqueBitmap7x7MN": "BoutiqueBitmap7x7MN-Regular.ttf",
    "SelyodkaMiniMN": "SelyodkaMiniMN-Regular.ttf",
    "KhurenMN": "KhurenMN-Regular.ttf",
    "MananMN": "MananMN-Regular.ttf",
    "ClearSansMN": "ClearSansMN-Regular.ttf",
    "RoundoMN": "RoundoMN-Regular.ttf",
    "EzarionMN": "EzarionMN-Regular.ttf",
    "TanugoMN": "TanugoMN-Regular.ttf",
    "UtasMN": "UtasMN-Regular.ttf",
    "GoMN": "GoMN-Regular.ttf",
    "GoMonoMN": "GoMonoMN-Regular.ttf",
    "InconsolataLGCMN": "InconsolataLGCMN-Regular.ttf",
    "TushaalMN": "TushaalMN-Regular.ttf",
    "UildverMN": "UildverMN-Regular.ttf",
    "PermanentMarkerMN": "PermanentMarkerMN-Regular.ttf",
    "DavalgaaMN": "DavalgaaMN-Regular.ttf",
    "PoppinsMN": "PoppinsMN-Regular.ttf",
    "ChildFunSansMN": "ChildFunSansMN-Regular.ttf",
    "LibreCaslonCondensedMN": "LibreCaslonCondensedMN-Regular.ttf",
    "NewsreaderDisplayMN": "NewsreaderDisplayMN-Regular.ttf",
    "512x16SerifMN": "512x16SerifMN-Regular.ttf",
    "LibreCaslonTextMN": "LibreCaslonTextMN-Regular.ttf",
    "TomyoMN": "TomyoMN-Regular.ttf",
    "WorkSansMN": "WorkSansMN-Regular.ttf",
    "FicusMN": "FicusMN-Regular.ttf",
    "InvolveMN": "InvolveMN-Regular.ttf",
    "KobzaMonoMN": "KobzaMonoMN-Regular.ttf",
    "BIZUDPGothicMN": "BIZUDPGothicMN-Regular.ttf",
    "KosugiMN": "KosugiMN-Regular.ttf",
}
# Basic Latin, Latin-1 punctuation, Cyrillic, the tugrik and numero signs, general punctuation, minus
UNICODES = "U+0020-007E,U+00A0,U+00AB,U+00BB,U+0400-04FF,U+2010-2027,U+2030,U+20AE,U+2116,U+2212"

total = 0
only = sys.argv[1:]
assert set(only) <= set(FILES), set(only) - set(FILES)
for name, fn in FILES.items():
    if only and name not in only:
        continue
    f = src / "build" / name / fn
    dst = out / f"{name}.woff2"
    subprocess.run([sys.executable, "-m", "fontTools.subset", str(f), f"--unicodes={UNICODES}", "--flavor=woff2",
                    "--layout-features=" + ("kern,mark,mkmk,ccmp,locl" if name in LITE else "*"), "--no-hinting", "--desubroutinize", f"--output-file={dst}"], check=True)
    total += dst.stat().st_size
    print(f"{name:28} {f.stat().st_size // 1024:4d} KB -> {dst.stat().st_size // 1024:3d} KB")
if only:
    sys.exit()
# DejaVu (Bitstream Vera licence: redistribution and subsetting allowed, names don't contain "Bitstream"/"Vera")
import urllib.request, tempfile
DEJAVU = {n: f"https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37.3/ttf/{n}.ttf" for n in ("DejaVuSans", "DejaVuSerif", "DejaVuSansMono")}
with tempfile.TemporaryDirectory() as tmp:
    for name, url in DEJAVU.items():
        f = pathlib.Path(tmp) / f"{name}.ttf"
        urllib.request.urlretrieve(url, f)
        dst = out / f"{name}.woff2"
        subprocess.run([sys.executable, "-m", "fontTools.subset", str(f), f"--unicodes={UNICODES}", "--flavor=woff2",
                        "--layout-features=*", "--no-hinting", "--desubroutinize", f"--output-file={dst}"], check=True)
        total += dst.stat().st_size
        print(f"{name:28} {f.stat().st_size // 1024:4d} KB -> {dst.stat().st_size // 1024:3d} KB")
print(f"total previews: {total // 1024} KB")
