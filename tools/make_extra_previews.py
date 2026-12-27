"""Builds WOFF2 preview subsets for the non-Google free fonts in EXTRA_FREE (added 2026-10-31).

Each source is the font's official file (or Fontsource's unsubsetted copy). The preview keeps only
Latin + Cyrillic + ₮ №, and is renamed "MonFont Preview NN" inside the font: under the OFL (and the
Bitstream Vera / Hack licences) a subset is a Modified Version, which may not use a Reserved Font
Name. Copyright and licence name records are kept. Downloads on the site point at the official files.

Usage:
    python tools/make_extra_previews.py [preview-name ...]
"""
import io, pathlib, sys, tarfile, tempfile, urllib.request, zipfile

import ots
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

here = pathlib.Path(__file__).resolve().parent.parent
out = here / "previews"
FS = "https://cdn.jsdelivr.net/fontsource/fonts/{}@latest/latin-400-normal.ttf"
FL = "https://fontlibrary.org/assets/fonts/"
GH = "https://raw.githubusercontent.com/"

# preview name: (source URL, member inside a zip or None, variable-font location or None)
SOURCES = {
    "DMSansMN": (GH + "gege-mn/dm-sans-mn/main/fonts/ttf/DMSansMN-Regular.ttf", None, None),
    "AdwaitaSans": (FS.format("adwaita-sans"), None, None),
    "AdwaitaMono": (FS.format("adwaita-mono"), None, None),
    "ArgentumSans": (FS.format("argentum-sans"), None, None),
    "FiraGO": (FS.format("firago"), None, None),
    "HauoraSans": (FS.format("hauora-sans"), None, None),
    "OpenRunde": (FS.format("open-runde"), None, None),
    "OpenDyslexic": (FS.format("opendyslexic"), None, None),
    "iAWriterQuattro": (FS.format("ia-writer-quattro"), None, None),
    "iAWriterMono": (FS.format("ia-writer-mono"), None, None),
    "iAWriterDuo": (FS.format("ia-writer-duo"), None, None),
    "Iosevka": (FS.format("iosevka"), None, None),
    "PitagonSansMono": (FS.format("pitagon-sans-mono"), None, None),
    "MapleMono": (FS.format("maple-mono"), None, None),
    "DINish": (GH + "playbeing/dinish/main/fonts/ttf/DINish/DINish-Regular.ttf", None, None),
    "Hack": (GH + "source-foundry/Hack/master/build/ttf/Hack-Regular.ttf", None, None),
    "LibraSans": (FL + "libra-sans/f603cd30e6aad824e4dd78e06303b91f/898f406452e8fe1ca12b9574aa949094/LibraSansRegular.ttf", None, None),
    "LibraSansModern": (FL + "libra-sans-modern/13740f175661b2eeb8442a7f55c7df37/a95712201f58677073ac3718faeaea40/LibraSansModernRegular.ttf", None, None),
    "LibraSerifModern": (FL + "libra-serif-modern/c4e1a594856aa86de73232004f7a2c14/fde8169988340ae66da188a2e335dd1a/LibraSerifModernRegular.otf", None, None),
    "Veleka": (FL + "veleka/584f559fc3138f92770b06014a7c119c/60771242ce2eeec807d9ea08b58b1d7a/VelekaRegular.otf", None, None),
    "CMUSerif": (FL + "cmu-serif/6fcdeb7a603e986ae49da1030eb1966b/01643be9fa75a4523c77ac348b242aed/CMUSerifRoman.ttf", None, None),
    "CMUSansSerif": (FL + "cmu-sans-serif/0da0d92e6bacf5e091c1ae85c4da581d/1b24573c1e6cf956df63c20903efe11d/CMUSansSerifMedium.ttf", None, None),
    "CMUBright": (FL + "cmu-bright/89df0df002bd3fe4185cc5d8f98a124c/ab3d145179022fb663f55f6a94e39ea8/CMUBrightRoman.ttf", None, None),
    "CMUConcrete": (FL + "cmu-concrete/4dc4d9812272fbd7cb913c389a001c50/c2cea5877a5cc064896ca11526a7dc46/CMUConcreteRoman.ttf", None, None),
    "CMUTypewriter": (FL + "cmu-typewriter/b6d120f7029a2f8b50af39054e05f1ef/c6d367cd3cb9d5b4c8fd3aca0fd169c7/CMUTypewriterTextRegular.ttf", None, None),
    "Coelacanth": (FL + "coelacanth/d40b6b08e184c21574151115a61a208d/e4100f3b73ad2317cc51d753e58a934d/CoelacanthRegular.otf", None, None),
    "Pfennig": (FL + "pfennig/8b5fa73ca4cf4cfa42d21b9f73f6060b/5f9297cd1d1e3d12b590f49735516e68/PfennigMedium.ttf", None, None),
    "Xolonium": (FL + "xolonium/e00c124f3e1b130e5ec2a7eee2f4f1b8/15f3a5a7a8424c8f843ba6c83bfc360d/XoloniumRegular.ttf", None, None),
    "MiamaNueva": (FL + "miama-nueva/9b82b0348ab54160865bc8cc9a6c434f/5a0aabc0ca89e6fc01dc68c23b1110cd/MiamaNuevaMedium.ttf", None, None),
    "DoulosSIL": ("https://software.sil.org/downloads/r/doulos/DoulosSIL-7.000.zip", "DoulosSIL-7.000/DoulosSIL-Regular.ttf", None),
    "FantasqueSansMono": ("https://github.com/belluzj/fantasque-sans/releases/download/v1.8.0/FantasqueSansMono-Normal.zip", "TTF/FantasqueSansMono-Regular.ttf", None),
    "IBM3270": ("https://github.com/rbanffy/3270font/releases/download/v3.0.1/3270_fonts_d916271.zip", "3270-Regular.ttf", None),
    "Fungal": ("https://gitlab.com/velvetyne/fungal/-/raw/main/fonts/ttf/Fungal-Grow400Thickness500.ttf", None, None),
    "Pecita": ("http://pecita.eu/b/Pecita.otf", None, None),
    # added 2026-12-22
    "Blaec": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Blaec/OpenType%20%28.otf%29/Blaec-Regular.otf", None, None),
    "DeltaBlock": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Delta%20Block/OpenType%20%28.otf%29/DeltaBlock-Regular.otf", None, None),
    "FirstTimeWriting": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/First%20Time%20Writing%21/OpenType%20%28.otf%29/FirstTimeWriting%21.otf", None, None),
    "Gridtile": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Gridtile/OpenType%20%28.otf%29/Gridtile.otf", None, None),
    "HomeVideo": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Home%20Video/OpenType%20%28.otf%29/HomeVideo-Regular.otf", None, None),
    "Jupiteroid": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Jupiteroid/OpenType%20%28.otf%29/Jupiteroid-Regular.otf", None, None),
    "LiberStruct": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Liber%20Struct/OpenType%20%28.otf%29/Liber-Struct.otf", None, None),
    "Novem": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Novem/OpenType%20%28.otf%29/Novem.otf", None, None),
    "OperationNapalm": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Operation%20Napalm/OpenType%20%28.otf%29/OperationNapalm-Regular.otf", None, None),
    "Pixelzone": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Pixelzone/TrueType%20%28.ttf%29/Pixelzone.ttf", None, None),
    "PublicPixel": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Public%20Pixel/OpenType%20%28.otf%29/PublicPixel.otf", None, None),
    "Unsightly": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Unsightly/TrueType%20%28.ttf%29/Unsightly.ttf", None, None),
    "VyazPixel": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Vyaz%20Pixel/TrueType%20%28.ttf%29/Vyaz%20Pixel.ttf", None, None),
    "Y224": ("https://raw.githubusercontent.com/ggbotnet/fonts-cc0/main/Y224/OpenType%20%28.otf%29/Y224.otf", None, None),
    "Agave": ("https://cdn.jsdelivr.net/fontsource/fonts/agave@latest/latin-400-normal.woff2", None, None),
    "AhmiPixel": ("https://cdn.jsdelivr.net/fontsource/fonts/ahmi-pixel@latest/latin-400-normal.woff2", None, None),
    "AhmiCode": ("https://cdn.jsdelivr.net/fontsource/fonts/ahmicode@latest/latin-400-normal.woff2", None, None),
    "AhmiPrint": ("https://cdn.jsdelivr.net/fontsource/fonts/ahmiprint@latest/latin-400-normal.woff2", None, None),
    "Aldot": ("https://cdn.jsdelivr.net/fontsource/fonts/aldot@latest/latin-400-normal.woff2", None, None),
    "Arboryx": ("https://cdn.jsdelivr.net/fontsource/fonts/arboryx@latest/latin-400-normal.woff2", None, None),
    "ArboryxMono": ("https://cdn.jsdelivr.net/fontsource/fonts/arboryx-mono@latest/latin-400-normal.woff2", None, None),
    "BubbleSans": ("https://cdn.jsdelivr.net/fontsource/fonts/bubble-sans@latest/latin-400-normal.woff2", None, None),
    "CMUClassicalSerif": ("https://cdn.jsdelivr.net/fontsource/fonts/cmu-classical-serif@latest/latin-500-italic.woff2", None, None),
    "CMUSansSerifDemiCondensed": ("https://cdn.jsdelivr.net/fontsource/fonts/cmu-sans-serif-demi-condensed@latest/latin-600-normal.woff2", None, None),
    "CMUSerifUprightItalic": ("https://cdn.jsdelivr.net/fontsource/fonts/cmu-serif-upright-italic@latest/latin-500-italic.woff2", None, None),
    "CMUTypewriterTextVariableWidth": ("https://cdn.jsdelivr.net/fontsource/fonts/cmu-typewriter-text-variable-width@latest/latin-500-normal.woff2", None, None),
    "D2Coding": ("https://cdn.jsdelivr.net/fontsource/fonts/d2coding@latest/korean-400-normal.woff2", None, None),
    "DepartureMono": ("https://cdn.jsdelivr.net/fontsource/fonts/departure-mono@latest/latin-400-normal.woff2", None, None),
    "DINDOT": ("https://cdn.jsdelivr.net/fontsource/fonts/dindot@latest/latin-400-normal.woff2", None, None),
    "DINishCondensed": ("https://cdn.jsdelivr.net/fontsource/fonts/dinish-condensed@latest/latin-400-normal.woff2", None, None),
    "DINishExpanded": ("https://cdn.jsdelivr.net/fontsource/fonts/dinish-expanded@latest/latin-400-normal.woff2", None, None),
    "Dinsical": ("https://cdn.jsdelivr.net/fontsource/fonts/dinsical:vf@latest/latin-wght-normal.woff2", None, None),
    "DotMatrixCode": ("https://cdn.jsdelivr.net/fontsource/fonts/dotmatrix-code@latest/latin-400-normal.woff2", None, None),
    "DotMatrixMono": ("https://cdn.jsdelivr.net/fontsource/fonts/dotmatrix-mono@latest/latin-400-normal.woff2", None, None),
    "DotMatrixSans": ("https://cdn.jsdelivr.net/fontsource/fonts/dotmatrix-sans@latest/latin-400-normal.woff2", None, None),
    "EasyTypeFocus": ("https://cdn.jsdelivr.net/fontsource/fonts/easytype-focus@latest/latin-400-normal.woff2", None, None),
    "EasyTypeSans": ("https://cdn.jsdelivr.net/fontsource/fonts/easytype-sans@latest/latin-400-normal.woff2", None, None),
    "EasyTypeSteady": ("https://cdn.jsdelivr.net/fontsource/fonts/easytype-steady@latest/latin-400-normal.woff2", None, None),
    "Garamontio": ("https://cdn.jsdelivr.net/fontsource/fonts/garamontio@latest/latin-400-normal.woff2", None, None),
    "Goeist": ("https://cdn.jsdelivr.net/fontsource/fonts/goeist@latest/latin-400-normal.woff2", None, None),
    "GoeistMono": ("https://cdn.jsdelivr.net/fontsource/fonts/goeist-mono@latest/latin-400-normal.woff2", None, None),
    "Hasklig": ("https://cdn.jsdelivr.net/fontsource/fonts/hasklig@latest/latin-400-normal.woff2", None, None),
    "Heuristica": ("https://cdn.jsdelivr.net/fontsource/fonts/heuristica@latest/latin-400-normal.woff2", None, None),
    "IoskeleyMono": ("https://cdn.jsdelivr.net/fontsource/fonts/ioskeley-mono@latest/latin-400-normal.woff2", None, None),
    "JuliaMono": ("https://cdn.jsdelivr.net/fontsource/fonts/juliamono@latest/latin-400-normal.woff2", None, None),
    "KatagamiMono": ("https://cdn.jsdelivr.net/fontsource/fonts/katagami-mono:vf@latest/full-wght-normal.woff2", None, None),
    "KatagamiRound": ("https://cdn.jsdelivr.net/fontsource/fonts/katagami-round:vf@latest/full-wght-normal.woff2", None, None),
    "KatagamiSans": ("https://cdn.jsdelivr.net/fontsource/fonts/katagami-sans:vf@latest/full-wght-normal.woff2", None, None),
    "KatagamiSerif": ("https://cdn.jsdelivr.net/fontsource/fonts/katagami-serif:vf@latest/full-wght-normal.woff2", None, None),
    "KatagamiText": ("https://cdn.jsdelivr.net/fontsource/fonts/katagami-text:vf@latest/full-wght-normal.woff2", None, None),
    "KibernetykMono": ("https://cdn.jsdelivr.net/fontsource/fonts/kibernetyk-mono@latest/latin-400-normal.woff2", None, None),
    "LandUIPro": ("https://cdn.jsdelivr.net/fontsource/fonts/landui-pro@latest/latin-400-normal.woff2", None, None),
    "Lavasciuga": ("https://cdn.jsdelivr.net/fontsource/fonts/lavasciuga@latest/latin-700-normal.woff2", None, None),
    "Leraw": ("https://cdn.jsdelivr.net/fontsource/fonts/leraw:vf@latest/arabic-wght-normal.woff2", None, None),
    "MedeoMono": ("https://cdn.jsdelivr.net/fontsource/fonts/medeo-mono:vf@latest/latin-wght-normal.woff2", None, None),
    "MedeoSans": ("https://cdn.jsdelivr.net/fontsource/fonts/medeo-sans:vf@latest/latin-wght-normal.woff2", None, None),
    "MedeoSerif": ("https://cdn.jsdelivr.net/fontsource/fonts/medeo-serif@latest/latin-400-normal.woff2", None, None),
    "Miracode": ("https://cdn.jsdelivr.net/fontsource/fonts/miracode@latest/latin-400-normal.woff2", None, None),
    "Monocraft": ("https://cdn.jsdelivr.net/fontsource/fonts/monocraft@latest/latin-400-normal.woff2", None, None),
    "NiniMono": ("https://cdn.jsdelivr.net/fontsource/fonts/nini-mono@latest/latin-400-normal.woff2", None, None),
    "NiniSans": ("https://cdn.jsdelivr.net/fontsource/fonts/nini-sans@latest/latin-400-normal.woff2", None, None),
    "Obvia": ("https://cdn.jsdelivr.net/fontsource/fonts/obvia:vf@latest/latin-wght-normal.woff2", None, None),
    "ObviaMono": ("https://cdn.jsdelivr.net/fontsource/fonts/obvia-mono:vf@latest/latin-wght-normal.woff2", None, None),
    "PlanetaireMonoText": ("https://cdn.jsdelivr.net/fontsource/fonts/planetaire-mono-text@latest/latin-400-normal.woff2", None, None),
    "PocketGull": ("https://cdn.jsdelivr.net/fontsource/fonts/pocketgull@latest/latin-400-normal.woff2", None, None),
    "PocketGullInline": ("https://cdn.jsdelivr.net/fontsource/fonts/pocketgull-inline@latest/latin-400-normal.woff2", None, None),
    "PocketGullMono": ("https://cdn.jsdelivr.net/fontsource/fonts/pocketgull-mono@latest/latin-400-normal.woff2", None, None),
    "PocketGullSlab": ("https://cdn.jsdelivr.net/fontsource/fonts/pocketgull-slab@latest/latin-400-normal.woff2", None, None),
    "PretendardStd": ("https://cdn.jsdelivr.net/fontsource/fonts/pretendard-std:vf@latest/latin-wght-normal.woff2", None, None),
    "RemedySans": ("https://cdn.jsdelivr.net/fontsource/fonts/remedy-sans@latest/latin-400-normal.woff2", None, None),
    "RemedySansUI": ("https://cdn.jsdelivr.net/fontsource/fonts/remedy-sans-ui@latest/latin-400-normal.woff2", None, None),
    "Solvik": ("https://cdn.jsdelivr.net/fontsource/fonts/solvik@latest/latin-400-normal.woff2", None, None),
    "TravellerScreen": ("https://cdn.jsdelivr.net/fontsource/fonts/traveller-screen@latest/latin-400-normal.woff2", None, None),
    "Unageo": ("https://cdn.jsdelivr.net/fontsource/fonts/unageo:vf@latest/latin-wght-normal.woff2", None, None),
    "VigilSerif": ("https://cdn.jsdelivr.net/fontsource/fonts/vigil-serif@latest/latin-400-normal.woff2", None, None),
    "Xiaolai": ("https://cdn.jsdelivr.net/fontsource/fonts/xiaolai@latest/chinese-simplified-400-normal.woff2", None, None),
    "XiaolaiMono": ("https://cdn.jsdelivr.net/fontsource/fonts/xiaolai-mono@latest/chinese-simplified-400-normal.woff2", None, None),
    "Yantar": ("https://cdn.jsdelivr.net/fontsource/fonts/yantar@latest/latin-400-normal.woff2", None, None),
    "Clickuper": ("https://fontlibrary.org/assets/downloads/clickuper/06f4e70a11c0ab9a595becb98b9a7b32/clickuper.zip", "Clickuper.ttf", None),
    "Crosterian": ("https://fontlibrary.org/assets/downloads/crosterian/130cb9edba0ebe449193f567332532e4/crosterian.zip", "Crosterian.ttf", None),
    "HussarBold": ("https://fontlibrary.org/assets/downloads/hussar-bold/358cdac985742e1616b3bbc5fbfa7f68/hussar-bold.zip", "HussarBd.otf", None),
    "LioraChip": ("https://raw.githubusercontent.com/LioraChen09/LioraChip10x12/main/fonts/LioraChip10x12_260928.ttf", None, None),
    "MahoneSans": ("https://raw.githubusercontent.com/Bronnel721/Mahone-Sans/main/Fonts/MahoneSansBold.ttf", None, None),
    "AlcoSans": ("https://raw.githubusercontent.com/kreativekorp/open-relay/master/AlcoSans/AlcoSans.ttf", None, None),
    "Fairfax": ("https://raw.githubusercontent.com/kreativekorp/open-relay/master/Fairfax/Fairfax.ttf", None, None),
    "LocalMono": ("https://raw.githubusercontent.com/skaft-software/local-typeface/main/fonts/static/mono/LocalMono-Regular.ttf", None, None),
    "Horta": (FL + "horta/8551728fb6df72908168efc55dbf80c9/6054f0d5e85d55c66f4d36b50c4f4606/HortaRegular.otf", None, None),
    "NaturalMono": (FL + "natural-mono/71247908da88c4adad4219724e219aff/f972331d46093843a279f5f117b58b7c/NaturalMonoRegular.ttf", None, None),
    "Dehuti": (FL + "dehuti/3516f81b97095022dfaa9aaa7e3eebd4/d6eee3266e3a788362c75736954e5c7b/DehutiBook.otf", None, None),
    "DraughtsmanA": (FL + "draughtsman-a/0bce0c7d052b26ba57055a72c7ad392b/1b0cd2c76171cf18e183bc896a9f5e2a/DraughtsmanARegular.ttf", None, None),
    "ConsolaMono": (FL + "consolamono/61cc2afcc4eca96efe7c6ebf178d39df/e2bec0073bba13897c8a28e927b65758/ConsolaMonoBook.ttf", None, None),
    "MonaspaceArgon": ("https://github.com/githubnext/monaspace/releases/download/v1.400/monaspace-variable-v1.400.zip", "Variable Fonts/Monaspace Argon/Monaspace Argon Var.ttf", None),
    "MonaspaceNeon": ("https://github.com/githubnext/monaspace/releases/download/v1.400/monaspace-variable-v1.400.zip", "Variable Fonts/Monaspace Neon/Monaspace Neon Var.ttf", None),
    "MonaspaceXenon": ("https://github.com/githubnext/monaspace/releases/download/v1.400/monaspace-variable-v1.400.zip", "Variable Fonts/Monaspace Xenon/Monaspace Xenon Var.ttf", None),
    "MonaspaceRadon": ("https://github.com/githubnext/monaspace/releases/download/v1.400/monaspace-variable-v1.400.zip", "Variable Fonts/Monaspace Radon/Monaspace Radon Var.ttf", None),
    "MonaspaceKrypton": ("https://github.com/githubnext/monaspace/releases/download/v1.400/monaspace-variable-v1.400.zip", "Variable Fonts/Monaspace Krypton/Monaspace Krypton Var.ttf", None),
    "IosevkaAile": ("https://github.com/be5invis/Iosevka/releases/download/v34.9.2/PkgTTF-Unhinted-IosevkaAile-34.9.2.zip", "IosevkaAile-Regular.ttf", None),
    "IosevkaEtoile": ("https://github.com/be5invis/Iosevka/releases/download/v34.9.2/PkgTTF-Unhinted-IosevkaEtoile-34.9.2.zip", "IosevkaEtoile-Regular.ttf", None),
    "Cozette": ("https://github.com/the-moonwitch/Cozette/releases/download/v.1.30.0/CozetteVector.ttf", None, None),
    "ArkPixel": ("https://github.com/TakWolf/ark-pixel-font/releases/download/2026.11.10/ark-pixel-font-12px-proportional-ttf-v2026.11.10.zip", "ark-pixel-12px-proportional-latin.ttf", None),
    "FusionPixel": ("https://github.com/TakWolf/fusion-pixel-font/releases/download/2026.11.10/fusion-pixel-font-12px-proportional-ttf-v2026.11.10.zip", "fusion-pixel-12px-proportional-latin.ttf", None),
    "M0Ink": ("https://raw.githubusercontent.com/Hei33enberg/m0ink-font/HEAD/fonts/ttf/M0Ink-Regular.ttf", None, None),
    "M0InkPunkt": ("https://raw.githubusercontent.com/Hei33enberg/m0ink-font/HEAD/fonts/ttf/M0InkPunkt-Regular.ttf", None, None),
    "Monixend": ("https://raw.githubusercontent.com/xls2009/Monixend-Font/HEAD/fonts/monixend.ttf", None, None),
    "CommonSerif": ("https://raw.githubusercontent.com/StefanPeev/Common-Serif/HEAD/fonts/variable_ttf/CommonSerif-VF.ttf", None, None),
    "FasilaSans": ("https://raw.githubusercontent.com/MohAlkurdi/fasila/HEAD/fonts/FasilaSans%5Bwght%5D.ttf", None, None),
    "FasilaSerif": ("https://raw.githubusercontent.com/MohAlkurdi/fasila/HEAD/fonts/FasilaSerif%5Bwght%5D.ttf", None, None),
    "FasilaRound": ("https://raw.githubusercontent.com/MohAlkurdi/fasila/HEAD/fonts/FasilaRound%5Bwght%5D.ttf", None, None),
    "FasilaMono": ("https://raw.githubusercontent.com/MohAlkurdi/fasila/HEAD/fonts/FasilaMono%5Bwght%5D.ttf", None, None),
    "FixelDisplay": ("https://raw.githubusercontent.com/MacPaw/Fixel/HEAD/fonts/ttf/FixelDisplay-Regular.ttf", None, None),
    "FixelText": ("https://raw.githubusercontent.com/MacPaw/Fixel/HEAD/fonts/ttf/FixelText-Regular.ttf", None, None),
    "PICO8": ("https://raw.githubusercontent.com/Pixel-Matter/polyglot-8bit-fonts/HEAD/pico-8/pico-8.ttf", None, None),
    "TIC80": ("https://raw.githubusercontent.com/Pixel-Matter/polyglot-8bit-fonts/HEAD/tic-80/tic-80.ttf", None, None),
    "StykhiiaText": ("https://raw.githubusercontent.com/TheTurkeyProgramist/stykhiia-fonts/HEAD/fonts/ttf/StykhiiaText-Regular.ttf", None, None),
    "ArpicSans": ("https://raw.githubusercontent.com/arpicme/Arpic-Fonts/HEAD/Arpic-Fonts/Arpic-Sans.ttf", None, None),
    "BitigMonument": ("https://raw.githubusercontent.com/bitigfonts/bitig-fonts/HEAD/fonts/ttf/BitigMonument-Bold.ttf", None, None),
    "BitigOrkhon": ("https://raw.githubusercontent.com/bitigfonts/bitig-fonts/HEAD/fonts/ttf/BitigOrkhon-Regular.ttf", None, None),
    "BitigUI": ("https://raw.githubusercontent.com/bitigfonts/bitig-fonts/HEAD/fonts/ttf/BitigUI-Regular.ttf", None, None),
    "AcariSans": ("https://raw.githubusercontent.com/cssobral2013/acari-sans/HEAD/fonts/vf/AcariSans%5Bwght%5D.ttf", None, None),
    "TerminusPixel": ("https://raw.githubusercontent.com/Dezinger/terminus-pixel/HEAD/TerminusPixel16-Bold.ttf", None, None),
    "Tiny5Mono": ("https://raw.githubusercontent.com/Gissio/font_Tiny5Mono/HEAD/fonts/ttf/Tiny5Mono-Regular.ttf", None, None),
    "QazaqGrotesk": ("https://raw.githubusercontent.com/mugid/qazaq-grotesk/HEAD/public/fonts/QazaqGrotesk-Regular.ttf", None, None),
    "OverusedGrotesk": ("https://raw.githubusercontent.com/RandomMaerks/Overused-Grotesk/HEAD/fonts/ttf/OverusedGrotesk-Regular.ttf", None, None),
    "PhlattGrotesk": ("https://raw.githubusercontent.com/RandomMaerks/Phlatt-Grotesk/HEAD/old/PhlattGrotesk-Regular.ttf", None, None),
    "MaokenAssortedSansLite": ("https://raw.githubusercontent.com/maoken-fonts/MaokenAssortedSans/HEAD/lite%20version/MaokenAssortedSans-Lite.ttf", None, None),
    "HowlingEqHiSansLite": ("https://raw.githubusercontent.com/howlingFounts/EqHiSans/HEAD/fonts/variable-lite/HowlingEqHiSansLite%5Bwght%2Cwdth%5D.ttf", None, None),
    "TekitouPoem": ("https://raw.githubusercontent.com/Hagi42/TekitouPoem-Font/HEAD/TekitouPoem.ttf", None, None),
    "Lentariso": ("https://raw.githubusercontent.com/Bry10022/Lentariso/HEAD/TTFs/Lentariso-Re.ttf", None, None),
    "Yftoowhy": ("https://raw.githubusercontent.com/Bry10022/YftoowhyFont/HEAD/Yftoow-R.ttf", None, None),
    "KytoonOne": ("https://raw.githubusercontent.com/michaelsfonts/kytoon/HEAD/fonts/ttf/KytoonOne-Regular.ttf", None, None),
    "HauntedBevel": ("https://raw.githubusercontent.com/HauntedCrusader/haunted-bevel-font/HEAD/fonts/ttf/HauntedBevel-Regular.ttf", None, None),
    "BloxwapSans": ("https://raw.githubusercontent.com/bloxwap/font/HEAD/apps/docs/assets/og/BloxwapSans-Black.ttf", None, None),
    "Samaano": ("https://raw.githubusercontent.com/mitradranirban/samaano-fonts/HEAD/sources/Samaano-VF%231.ttf", None, None),
    "Thickmarker": ("https://raw.githubusercontent.com/OpenLilyPondFonts/improviso/HEAD/supplementary-fonts/Thickmarker.otf", None, None),
    "ultlf": ("https://raw.githubusercontent.com/ultlang/ultlf/HEAD/files/ultlf.ttf", None, None),
    "Russolo": ("https://raw.githubusercontent.com/laerm0/Russolo/HEAD/fonts/variable/Russolo%5Bopsz%2Cwght%5D.ttf", None, None),
    "IsamiRiDisplay": ("https://raw.githubusercontent.com/isamirivers/IsamiRi-Display/HEAD/font/ttf/IsamiRiDisplayBold.ttf", None, None),
    "overdozesans": ("https://raw.githubusercontent.com/isamirivers/overdoze-sans/HEAD/overdozesans.ttf", None, None),
    "GeistPixel": ("https://raw.githubusercontent.com/kazlica/geist-pixel-cyrillic/HEAD/fonts/variable/GeistPixel%5BELSH%5D.ttf", None, None),
    "Scripbook": ("https://raw.githubusercontent.com/slyhi/scripbook/HEAD/fonts/ttf/Scripbook.ttf", None, None),
    "Edwin": ("https://raw.githubusercontent.com/MuseScoreFonts/Edwin/HEAD/Edwin-Roman.otf", None, None),
    "Walleye": ("https://raw.githubusercontent.com/chuckmasterson/walleye/HEAD/usable-otf-files/Walleye.otf", None, None),
    "OutpostMono": ("https://raw.githubusercontent.com/ursooperduper/outpost-mono/HEAD/fonts/otf/OutpostMono-Regular.otf", None, None),
    "NeverMind": ("https://raw.githubusercontent.com/xmindltd/nevermind/HEAD/fonts/NeverMind/NeverMind-Regular.ttf", None, None),
    "NeverMindSlab": ("https://raw.githubusercontent.com/xmindltd/nevermind/HEAD/fonts/NeverMindFamily/NeverMindSlab/NeverMindSlab-Regular.ttf", None, None),
    "Savraska": ("https://raw.githubusercontent.com/takiz/savraska/HEAD/Savraska.ttf", None, None),
    "ChillDIN": ("https://raw.githubusercontent.com/Warren2060/ChillDIN-ChillDINGothic/HEAD/ChillDIN%20v1.100/otf/ChillDIN-Regular.otf", None, None),
    "Amstelvar": ("https://raw.githubusercontent.com/googlefonts/amstelvar-avar2/HEAD/Fonts/variable/Amstelvar%5B...%2CGRAD%2Copsz%2Cwdth%2Cwght%5D.ttf", None, None),
    "HovrDatum": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/datum/fonts/Datum-Regular.ttf", None, None),
    "HovrFolio": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/folio/fonts/Folio-Regular.ttf", None, None),
    "HovrRelay": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/relay/fonts/Relay-Regular.ttf", None, None),
    "Rekha": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/rekha/fonts/Rekha-Regular.ttf", None, None),
    "Ritsa": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/ritsa/fonts/Ritsa-Regular.ttf", None, None),
    "Kitblock": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/kitblock/fonts/Kitblock-Regular.ttf", None, None),
    "HovrNovelette": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/novelette/fonts/HovrNovelette-Regular.ttf", None, None),
    "HovrToos": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/pixel/proofs/fonts/HovrToos-Regular.ttf", None, None),
    "HovrTogloom": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/pixel/proofs/fonts/HovrTogloom-Regular.ttf", None, None),
    "HovrAyan": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/pixel/proofs/fonts/HovrAyan-Regular.ttf", None, None),
    "HovrKhev": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/HEAD/pixel/proofs/fonts/HovrKhev-Regular.ttf", None, None),
    "Cakra": ("https://raw.githubusercontent.com/OoM-Type/Cakra-Typeface/HEAD/Desktop%20Fonts/Cakra-Normal.otf", None, None),
    "Consettro": ("https://raw.githubusercontent.com/Bry10022/Consettro/HEAD/Consettro.ttf", None, None),
    "FFWDSans": ("https://raw.githubusercontent.com/oknicedev/ffwd/HEAD/fonts/ttf/FFWDSans-Regular.ttf", None, None),
    "FFWDMono": ("https://raw.githubusercontent.com/oknicedev/ffwd/HEAD/fonts/ttf/FFWDMono-Regular.ttf", None, None),
    "IoTermina": ("https://raw.githubusercontent.com/apeir-n/font-iotermina/HEAD/IoTermina/TTF/IoTermina-Regular.ttf", None, None),
    "Level": ("https://raw.githubusercontent.com/AWikia/Level/HEAD/Level-Regular.ttf", None, None),
    "Munson": ("https://raw.githubusercontent.com/PJMiller/Munson/HEAD/Munson_Bold.otf", None, None),
    "NMilanadE": ("https://raw.githubusercontent.com/PROMAN-11/NMilana/HEAD/NMilana_dE.ttf", None, None),
    "STricky": ("https://raw.githubusercontent.com/michaelsfonts/S-Tricky/HEAD/STricky-Regular.ttf", None, None),
    "SmackDab": ("https://raw.githubusercontent.com/ZorinOS/smack-dab/HEAD/fonts/SmackDab-Regular.ttf", None, None),
    "StarlightHeartsV2": ("https://raw.githubusercontent.com/xlqtv/starlight-hearts-font/HEAD/StarlightHeartsV2.ttf", None, None),
    "TalhaMono": ("https://raw.githubusercontent.com/arnaudmatheus/talha-mono/HEAD/fonts/otf/TalhaMono-Regular.otf", None, None),
    "Tequila": ("https://raw.githubusercontent.com/tigger-developer/tigger-fonts/HEAD/tequila/Tequila-Regular.ttf", None, None),
    "VeryPeriSerif": ("https://raw.githubusercontent.com/rahatulyerbolat05-dotcom/Very-Peri-serif/HEAD/fonts/ttf/VeryPeriSerif-Regular.ttf", None, None),
    "YonMonoFude": ("https://raw.githubusercontent.com/yon-language/yon-fonts/HEAD/fonts/ttf/YonMonoFude-Regular.ttf", None, None),
    "YonMonoMincho": ("https://raw.githubusercontent.com/yon-language/yon-fonts/HEAD/fonts/ttf/YonMonoMincho-Regular.ttf", None, None),
    "ZellesSerif": ("https://raw.githubusercontent.com/pzelle/zelles-serif/HEAD/full/zelles-serif-regular.ttf", None, None),
    "ScienceGothicMono": ("https://raw.githubusercontent.com/roest1/fonts/HEAD/ScienceGothicMono.ttf", None, None),
    "GaramontioSans": ("https://raw.githubusercontent.com/jopetty/garamontio-tex/HEAD/texmf/fonts/truetype/public/garamontiosans/GaramontioSans-Regular.ttf", None, None),
    "Lesca": ("https://raw.githubusercontent.com/ballmax/lesca/HEAD/fonts/ttf/Lesca-Regular.ttf", None, None),
    "Ueberschriften": ("https://raw.githubusercontent.com/ben-wf/ueberschriften-font/HEAD/fonts/ttf/ueberschriften-variable.ttf", None, None),
    "TorchletteSans": ("https://raw.githubusercontent.com/suchow/torchlette-sans/HEAD/fonts/ttf/TorchletteSans-Regular.ttf", None, None),
    "Codescopix": ("https://raw.githubusercontent.com/ArtemAvramenko/codescopix/HEAD/Codescopix.ttf", None, None),
    "Fifteen": ("https://raw.githubusercontent.com/burodepeper/fifteen/HEAD/build/ttf/Fifteen-Regular.ttf", None, None),
    "Sevenish": ("https://raw.githubusercontent.com/SauceDLX/Sevenish/HEAD/Sevenish.ttf", None, None),
    "MyanmarPauklay": ("https://raw.githubusercontent.com/khmertype/Pauklay/HEAD/Release/MyanmarPauklay.ttf", None, None),
    "BoecklinsUniverse": ("https://www.peter-wiegel.de/Fonts/BoecklinsUniverse.zip", "Boecklins Universe.ttf", None),
    "CATLinz": ("https://www.peter-wiegel.de/Fonts/CATLinz_1.8.zip", "CATLinz_1.8.ttf", None),
    "EirikRaude": ("https://www.peter-wiegel.de/Fonts/EirikRaude.zip", "Eirik Raude.ttf", None),
    "FetteBauerscheAntiquaUNZPro": ("https://www.peter-wiegel.de/Fonts/FetteBauerscheAntiqua.zip", "FetteBauerscheAntiqua/Fette Bauersche Antiqua UNZ1.ttf", None),
    "IsarCAT": ("https://www.peter-wiegel.de/Fonts/IsarCAT.zip", "IsarCAT.ttf", None),
    "Proletarsk": ("https://www.peter-wiegel.de/Fonts/Proletarsk.zip", "Proletarsk.ttf", None),
    "TGL1209601": ("https://www.peter-wiegel.de/Fonts/TGL12096_01_ttf.zip", "TGL12096.01.ttf", None),
    "Zyxali": ("https://www.peter-wiegel.de/Fonts/Zyxali.zip", "Zyxali.ttf", None),
    "ChunkFiveEx": ("https://www.peter-wiegel.de/Fonts/Chunkfive%20Ex.zip", "Chunkfive Ex.ttf", None),
    "CooldownSans": ("https://raw.githubusercontent.com/Yukisando/cooldown-font/HEAD/fonts/Cooldown-Lab.ttf", None, None),
    "RosalindSerif": ("https://raw.githubusercontent.com/researchgate/rosalind-serif/HEAD/dist/ttf/Rosalind%20Serif%20-%20Regular.ttf", None, None),
    "TrulleMonoSlab": ("https://raw.githubusercontent.com/w1hm1/trulle-mono/HEAD/fonts/trulle-mono-slab-normalregularupright.ttf", None, None),
    "Primavera": ("https://raw.githubusercontent.com/speedeeps123456789/primavera/HEAD/fonts/Primavera-Bare.ttf", None, None),
    "WladiSans": ("https://raw.githubusercontent.com/cssobral2013/Wladi-Sans/HEAD/fonts/ttf/WladiSans-Regular.ttf", None, None),
    "UKIJElipbe": ("https://raw.githubusercontent.com/Uyghur-Institute/Uyghur-Fonts-UKIJ/HEAD/UKIJ/UKIJElipbe.ttf", None, None),
    "UKIJElipbeBold": ("https://raw.githubusercontent.com/Uyghur-Institute/Uyghur-Fonts-UKIJ/HEAD/UKIJ/UKIJElipbe-b.ttf", None, None),
    "UKIJElipbeChekitlik": ("https://raw.githubusercontent.com/Uyghur-Institute/Uyghur-Fonts-UKIJ/HEAD/UKIJ/UKIJElipbeCh.ttf", None, None),
    "UKIJElipbeChekitlikBold": ("https://raw.githubusercontent.com/Uyghur-Institute/Uyghur-Fonts-UKIJ/HEAD/UKIJ/UKIJElipbeCh-b.ttf", None, None),
    "Lato": ("https://www.latofonts.com/files/Lato2OFL.zip", "Lato2OFL/Lato-Regular.ttf", None),
    "NebulaSans": ("https://www.nebulasans.com/download/NebulaSans-1.010.zip", "OTF/NebulaSans-Book.otf", None),
    "ZhuqueFangsong": ("https://github.com/TrionesType/zhuque/releases/download/v0.212/ZhuqueFangsong-v0.212.zip", "ZhuqueFangsong-Regular.ttf", None),
    "KawkabMono": ("https://github.com/aiaf/kawkab-mono/releases/download/v0.501/kawkab-mono-0.501.zip", "kawkab-mono-0.501/KawkabMono-Regular.otf", None),
    "Monoid": ("https://raw.githubusercontent.com/larsenwork/monoid/release/Monoid.zip", "Monoid-Regular.ttf", None),
    "Myna": ("https://raw.githubusercontent.com/sayyadirfanali/Myna/HEAD/fonts/Myna-Regular.ttf", None, None),
    "FairfaxHD": ("https://raw.githubusercontent.com/kreativekorp/open-relay/HEAD/FairfaxHD/FairfaxHD.ttf", None, None),
    "Greybeard": ("https://github.com/flowchartsman/greybeard/releases/download/v1.0.0/Greybeard-v1.0.0-ttf.zip", "Greybeard-16px.ttf", None),
    "Eldur": ("https://github.com/molarmanful/eldur/releases/download/v0.0.5/eldur.ttf", None, None),
    "B2Hana": ("https://raw.githubusercontent.com/max32002/max-hana/HEAD/ttf/B2Hana-Regular.ttf", None, None),
    "OctalTitan": ("https://github.com/octalmesh/octalfont-titan/releases/download/v0.003/OctalTitan-Regular.ttf", None, None),
    "ArcticonsSans": ("https://github.com/Arcticons-Team/Arcticons-Font/releases/download/0.900/Arcticons-Font-0.900.zip", "Arcticons-Font-0.900/fonts/ttf/ArcticonsSans-Regular.ttf", None),
    "MyiaDidot": ("https://github.com/ghschaden/MyiaDidot/releases/download/v0.900/MyiaDidot-0.900.zip", "MyiaDidot-0.900/ttf/MyiaDidot-Regular.ttf", None),
    "VotoSerifGXExtended": ("https://raw.githubusercontent.com/twardoch/varfonts-ofl/HEAD/VotoSerifGX-OFL/Sources/02-wdth-extrapol/master_ttf_interpolatable/VotoSerifGX-ExtendedBoldText.ttf", None, None),
    "VotoSerifGXCondensed": ("https://raw.githubusercontent.com/twardoch/varfonts-ofl/HEAD/VotoSerifGX-OFL/Sources/02-wdth-extrapol/master_ttf_interpolatable/VotoSerifGX-CondensedDisplay.ttf", None, None),
    "BuenaMono": ("https://raw.githubusercontent.com/buenagames/buena-mono/HEAD/fonts/variable/BuenaMono-VF.ttf", None, None),
    "GroefSans": ("https://raw.githubusercontent.com/jtorhoff/groef-sans/HEAD/fonts/ttf/GroefSans-Regular.ttf", None, None),
    "Mona10x12": ("https://github.com/MonadABXY/mona-font/releases/download/2026.10.09/MonaFont-ttf.zip", "Mona/01 Main/Mona10x12.ttf", None),
    "Mona8x12": ("https://github.com/MonadABXY/mona-font/releases/download/2026.10.09/MonaFont-ttf.zip", "Mona/01 Main/Mona8x12.ttf", None),
    "AukeraCyrillic": ("https://mutno.me/fonts/files/aukera-cyrillic.otf", None, None),
    "JaroCyrillic": ("https://mutno.me/fonts/files/jaro-cyrillic.otf", None, None),
    "Colatemta": ("https://mutno.me/fonts/files/colatemta.zip", "Colatemta.otf", None),
    "Xarrovv": ("https://dimka.com/fonts/Xarrovv/Xarrovv.zip", "Xarrovv/Xarrovv.otf", None),
    "Wimzik": ("https://dimka.com/fonts/wimzik/Wimzik.otf", None, None),
    "Dimica": ("https://dimka.com/fonts/Dimica/Dimica-Light.otf", None, None),
    "ChillHuoKai": ("https://github.com/Warren2060/ChillMovableType/releases/download/HuoKaiv1.000/ChillHuoKai.zip", "ChillHuoKai_Regular.otf", None),
    "SotyrFangsong": ("https://github.com/Hulenkius/sotyr/releases/download/v0.23-beta/SotyrFangsong-Regular.ttf", None, None),
    "TogeMaruGothic": ("https://okoneya.jp/font/TogeMaruGothic_v1.0.zip", "TogeMaruGothic_v1.0/TogeMaruGothic-900-Black.ttf", None),
    "TimemachineWa": ("https://modi.jpn.org/download/MODI_timemachine-wa_2017_0930.zip", "MODI_timemachine-wa_2017_0930/timemachine-wa.ttf", None),
    "Charito": ("https://raw.githubusercontent.com/YasenVN/charito/HEAD/Charito.ttf", None, None),
    "KafkaHand": ("https://raw.githubusercontent.com/Kizaialt/monfont-hands/HEAD/fonts/KafkaHand-Regular.ttf", None, None),
    "StalinPencil": ("https://raw.githubusercontent.com/Kizaialt/monfont-hands/HEAD/fonts/StalinPencil-Regular.ttf", None, None),
    "MarkerCapsMN": ("https://raw.githubusercontent.com/Kizaialt/monfont-hands/HEAD/fonts/MarkerCapsMN-Regular.ttf", None, None),
    "EinsteinNotes": ("https://raw.githubusercontent.com/Kizaialt/monfont-hands/HEAD/fonts/EinsteinNotes-Regular.ttf", None, None),
    "MongolBichmel": ("https://raw.githubusercontent.com/Kizaialt/monfont-hands/HEAD/fonts/MongolBichmel-Regular.ttf", None, None),
    "MongolBekh": ("https://raw.githubusercontent.com/Kizaialt/monfont-hands/HEAD/fonts/MongolBekh-Regular.ttf", None, None),
    "ZevteiMN": ("https://raw.githubusercontent.com/Kizaialt/monfont-hands/HEAD/fonts/ZevteiMN-Regular.ttf", None, None),
    "PoetMN": ("https://raw.githubusercontent.com/Kizaialt/poet-font/HEAD/fonts/PoetMN-Regular.ttf", None, None),
    "YavuukhulanMN": ("https://raw.githubusercontent.com/Kizaialt/yavuukhulan-font/HEAD/YavuukhulanMN-Regular.ttf", None, None),
    "HussarPrint": ("https://fontlibrary.org/assets/downloads/hussar-print/1364bc7ab675e9d6cfc0afc73b3fec0e/hussar-print.zip", "HussarPrintA.otf", None),
    "HussarSzturm": ("https://fontlibrary.org/assets/downloads/hussar-szturm/821e82c526a0dac7c3686c461054fb14/hussar-szturm.zip", "HussarSzturm.otf", None),
    "Sztylet": ("https://fontlibrary.org/assets/downloads/sztylet/038189c773c5df0967987ddcb0fa2fc8/sztylet.zip", "SztyletBd.otf", None),
    "BabelstoneModern": ("https://fontlibrary.org/assets/downloads/babelstone-modern/1fe2f5b6a0c5236fd1b07fc560ad6c1d/babelstone-modern.zip", "BabelStoneModern.ttf", None),
    "VEGESIGNES": ("https://fontlibrary.org/assets/downloads/vegesignes/5707981fd46102548acbc3be02ef31da/vegesignes.zip", "VEGESIGNES copie.ttf", None),
    "Kaligrafica": ("https://fontlibrary.org/assets/downloads/kaligrafica-kaligraf/f5fa94490360f0e2bdb3964907ab2fcb/kaligrafica-kaligraf.zip", "Kaligrafica.ttf", None),
    "Achieve": ("https://raw.githubusercontent.com/Isosceles/Achieve/e7bdd201e91f/fonts/ttf/Achieve-Regular.ttf", None, None),
    "BatumiSans": ("https://raw.githubusercontent.com/Borbalo/batumi-sans/54bd9ec7c6e3/fonts/variable/BatumiSans%5Bwdth,wght%5D.ttf", None, None),
    "BatumiSansRounded": ("https://raw.githubusercontent.com/Borbalo/batumi-sans/54bd9ec7c6e3/fonts/variable/BatumiSansRounded%5Bwdth,wght%5D.ttf", None, None),
    "Bukvotron": ("https://raw.githubusercontent.com/darko-sys/bukvotron/27ae0bebc057/fonts/Bukvotron-Regular.ttf", None, None),
    "CactusClassicalSerif": ("https://raw.githubusercontent.com/google/fonts/main/ofl/cactusclassicalserif/CactusClassicalSerif-Regular.ttf", None, None),
    "ChocolateClassicalSans": ("https://raw.githubusercontent.com/google/fonts/main/ofl/chocolateclassicalsans/ChocolateClassicalSans-Regular.ttf", None, None),
    "DenseDisplay": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/d5bdda3326d42d04564eca606affcaefd3c1f1ad/dense-display/fonts/DenseDisplay-Regular.ttf", None, None),
    "Giphurs": ("https://raw.githubusercontent.com/Corne2Plum3/Giphurs/ae4a8d0dd1a8/fonts/ttf/Giphurs-Regular.ttf", None, None),
    "GiphursExtraBlack": ("https://raw.githubusercontent.com/Corne2Plum3/Giphurs/ae4a8d0dd1a8/fonts/ttf/GiphursExtraBlack-Regular.ttf", None, None),
    "Guidy": ("https://raw.githubusercontent.com/collectivetypeworks/Guidy/c9b90a59ac29/Guidy.otf", None, None),
    "HovrSelvedge": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/d5bdda3326d42d04564eca606affcaefd3c1f1ad/selvedge/fonts/HovrSelvedge-Regular.otf", None, None),
    "Lytkin": ("https://raw.githubusercontent.com/collectivetypeworks/Lytkin/b9516fb5ff1a/fonts/ttf/Lytkin-Regular.ttf", None, None),
    "MedeoPixel": ("https://raw.githubusercontent.com/DNFDEVS/medeo-font/dafdc89b1be3/fonts/MedeoPixel/ttf/MedeoPixel-Square.ttf", None, None),
    "Octahedron": ("https://raw.githubusercontent.com/Fox-Novak/octahedron/8df24085ff0e/Octahedron-Regular.ttf", None, None),
    "PiaroSerif": ("https://raw.githubusercontent.com/nikolaikushner/piaro-serif/df07a8975f02/fonts/variable/PiaroSerif%5Bwght%5D.ttf", None, None),
    "PicksDisplay": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/d5bdda3326d42d04564eca606affcaefd3c1f1ad/picks-display/release/Desktop/PicksDisplay-Regular.ttf", None, None),
    "PlayfairDisplay": ("https://raw.githubusercontent.com/google/fonts/main/ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf", None, None),
    "PlayfairDisplaySC": ("https://raw.githubusercontent.com/google/fonts/main/ofl/playfairdisplaysc/PlayfairDisplaySC-Regular.ttf", None, None),
    "Ruda": ("https://raw.githubusercontent.com/google/fonts/main/ofl/ruda/Ruda%5Bwght%5D.ttf", None, None),
    "Spritulo": ("https://raw.githubusercontent.com/HaleyHalcyon/spritulo/28b4055fa417/fonts/Spritulo-Regular.ttf", None, None),
    "TalynBrush": ("https://raw.githubusercontent.com/christophbuehler/talyn-brush/84f1c7342baf/fonts/TalynBrush-Regular.ttf", None, None),
    "TetheraMono": ("https://raw.githubusercontent.com/Tsogbat/hovr-type/d5bdda3326d42d04564eca606affcaefd3c1f1ad/tethera-mono/fonts/static/TetheraMono-Regular.ttf", None, None),
}
# Basic Latin, Latin-1 punctuation, Cyrillic, the tugrik and numero signs, general punctuation, minus
UNICODES = [*range(0x20, 0x7F), 0xA0, 0xAB, 0xBB, *range(0x400, 0x500), *range(0x2010, 0x2028), 0x2030, 0x20AE, 0x2116, 0x2212]
KEEP_NAMES = {0, 7, 8, 9, 11, 12, 13, 14}   # copyright, trademark, vendor, designer, URLs, licence
# Liberation comes as one .tar.gz (added 2026-12-23; until then its cards showed nothing unless the font was installed)
LIBERATION = "https://github.com/liberationfonts/liberation-fonts/files/7261482/liberation-fonts-ttf-2.1.5.tar.gz"
SOURCES |= {n: (LIBERATION, f"liberation-fonts-ttf-2.1.5/{n}-Regular.ttf", None) for n in ("LiberationSans", "LiberationSerif", "LiberationMono")}


def fetch(url, member):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (MonFont preview builder)"})
    data = urllib.request.urlopen(req, timeout=120).read()
    if member and url.endswith(".tar.gz"):
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            return tar.extractfile(member).read()
    if member:
        data = zipfile.ZipFile(io.BytesIO(data)).read(member)
    return data


def build(name, data, location, index):
    font = TTFont(io.BytesIO(data))
    if "fvar" in font:   # pin every axis: wght at 400 when it can be, the rest at their defaults
        pins = {a.axisTag: 400 if a.axisTag == "wght" and a.minValue <= 400 <= a.maxValue else a.defaultValue
                for a in font["fvar"].axes}
        font = instancer.instantiateVariableFont(font, {**pins, **(location or {})})
    opts = Options()
    opts.flavor = "woff2"
    # default feature set (kerning, ligatures, contextual forms, marks); stylistic alternates are not needed for a preview
    opts.hinting = False
    opts.desubroutinize = True
    opts.name_IDs = ["*"]
    sub = Subsetter(opts)
    sub.populate(unicodes=UNICODES)
    sub.subset(font)
    for t in ("STAT", "fvar", "avar", "gvar", "HVAR", "MVAR"):
        if t in font:
            del font[t]
    nt = font["name"]
    nt.names = [n for n in nt.names if n.nameID in KEEP_NAMES]
    fam = f"MonFont Preview {index:02d}"
    for nid, val in ((1, fam), (2, "Regular"), (3, f"{fam};preview"), (4, fam), (6, fam.replace(" ", "") + "-Regular"),
                     (10, f"Latin+Cyrillic preview subset of {name} for monfont.space, renamed as the font licence requires for modified versions. Not for download.")):
        nt.setName(val, nid, 3, 1, 0x409)
    if "CFF " in font:   # CFF fonts carry their names a second time
        cff = font["CFF "].cff
        cff.fontNames = [fam.replace(" ", "") + "-Regular"]
        top = cff.topDictIndex[0]
        top.FullName, top.FamilyName, top.Weight = fam, fam, "Regular"
    if "glyf" in font:   # browsers accept the "overlapping contours" flag on a glyph's first point only (Iosevka Aile sets it on more)
        for g in font["glyf"].glyphs.values():
            g.expand(font["glyf"])
            if g.numberOfContours > 0:
                for k in range(1, len(g.flags)):
                    g.flags[k] &= 0xBF
    font.flavor = None
    with tempfile.TemporaryDirectory() as tmp:   # the sanitizer browsers use: a preview it refuses would show in a fallback font
        sfnt = pathlib.Path(tmp) / "preview.ttf"
        font.save(sfnt)
        r = ots.sanitize(str(sfnt), capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"{name}: browsers would refuse this preview: {(r.stderr or r.stdout).strip()[:300]}")
    font.flavor = "woff2"
    dst = out / f"{name}.woff2"
    font.save(dst)
    return dst


def main(only=()):
    out.mkdir(exist_ok=True)
    total = 0
    for i, (name, (url, member, location)) in enumerate(SOURCES.items(), 1):
        if only and name not in only:
            continue
        try:
            data = fetch(url, member)
        except Exception as e:   # a source moved: keep the preview built earlier, if there is one
            kept = out / f"{name}.woff2"
            print(f"{name:20} SOURCE FAILED ({e}); {'kept existing preview' if kept.exists() else 'NO PREVIEW'}")
            if kept.exists():
                total += kept.stat().st_size
            continue
        dst = build(name, data, location, i)
        total += dst.stat().st_size
        print(f"{name:20} {len(data) // 1024:5d} KB -> {dst.stat().st_size // 1024:3d} KB")
    print(f"total extra previews: {total // 1024} KB")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
