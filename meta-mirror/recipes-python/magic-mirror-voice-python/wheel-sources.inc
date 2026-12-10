# Exact wheels selected for CPython 3.12 on aarch64. Regenerate this file
# deliberately after updating requirements; BitBake verifies every fetch.
SRC_URI += " \
    https://files.pythonhosted.org/packages/99/91/8acff4f5e50511b911bbccb72b8628a49c68ce14148cd9f6431094859a90/annotated_types-0.8.0-py3-none-any.whl;name=annotated-types;unpack=0 \
    https://files.pythonhosted.org/packages/a9/16/7757fb84c819accc7d7e9af5291b261e4abb8627ee040f99e7d35ef2457a/anyio-4.16.0-py3-none-any.whl;name=anyio;unpack=0 \
    https://files.pythonhosted.org/packages/a4/42/3b121b42b114919ffc6195a81c1c7065a465f62f46477fbdb87a07699e51/cloudpickle-3.1.3-py3-none-any.whl;name=cloudpickle;unpack=0 \
    https://files.pythonhosted.org/packages/12/b3/231ffd4ab1fc9d679809f356cebee130ac7daa00d6d6f3206dd4fd137e9e/distro-1.9.0-py3-none-any.whl;name=distro;unpack=0 \
    https://files.pythonhosted.org/packages/e8/2d/d2a548598be01649e2d46231d151a6c56d10b964d94043a335ae56ea2d92/flatbuffers-25.12.19-py2.py3-none-any.whl;name=flatbuffers;unpack=0 \
    https://files.pythonhosted.org/packages/7d/7b/6583b9f46ac3b9f359445d5ce1fee773ed4ed106acb098743cf6f19561a9/google_auth-2.63.4-py3-none-any.whl;name=google-auth;unpack=0 \
    https://files.pythonhosted.org/packages/7a/57/801f7c995ec4e10dbbdef160b37d9fb107d987a6fdc29ce9d2f6afeee98b/google_genai-3.8.0-py3-none-any.whl;name=google-genai;unpack=0 \
    https://files.pythonhosted.org/packages/04/4b/29cac41a4d98d144bf5f6d33995617b185d14b22401f75ca86f384e87ff1/h11-0.16.0-py3-none-any.whl;name=h11;unpack=0 \
    https://files.pythonhosted.org/packages/3a/99/f09b0debe5548a1c72bda118309d664b281d463670d7afc54094e21784ab/httpcore2-2.18.1-py3-none-any.whl;name=httpcore2;unpack=0 \
    https://files.pythonhosted.org/packages/ec/bc/be583006efe6a5bd50d64d3bbbea90d2bd42a5541868eda4d13359e17d18/httpx2-2.18.1-py3-none-any.whl;name=httpx2;unpack=0 \
    https://files.pythonhosted.org/packages/18/53/84099323c2ec4be98d935f63c033ac4151ee83836ca1050ede3b3aadf155/joblib-1.6.0-py3-none-any.whl;name=joblib;unpack=0 \
    https://files.pythonhosted.org/packages/c5/2f/297c88698964b0d8453bd95848228729418334c2754fdeecb0f1de3a4e44/narwhals-2.31.0-py3-none-any.whl;name=narwhals;unpack=0 \
    https://files.pythonhosted.org/packages/c2/22/82184e9a5b50a4a298e9f8fe0bd8cfc483672dbfea8a3b57c78e2376b139/numpy-2.5.5-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl;name=numpy;unpack=0 \
    https://files.pythonhosted.org/packages/4a/8f/1e43fb994513c7c7a9c6965272ef89d963c1bd4080993a6267bf913701d1/onnxruntime-1.32.0-cp312-cp312-manylinux_2_28_aarch64.whl;name=onnxruntime;unpack=0 \
    https://files.pythonhosted.org/packages/8a/33/dafd6822bebe463a9098951d06a0d88fb4f8c946ce087025bc4fa132e533/openwakeword-0.6.0-py3-none-any.whl;name=openwakeword;unpack=0 \
    https://files.pythonhosted.org/packages/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/packaging-26.4-py3-none-any.whl;name=packaging;unpack=0 \
    https://files.pythonhosted.org/packages/0b/5b/655cc1903e7a29fa381fe8a55e759ca4efb7d533bd2b49f1b73ccd96ab99/protobuf-7.37.0-cp310-abi3-manylinux2014_aarch64.whl;name=protobuf;unpack=0 \
    https://files.pythonhosted.org/packages/19/1f/3eefd5c84c35cae44549ce1c7f7e58f7945b34f5a6bce07a135438522073/pyasn1-0.6.5-py3-none-any.whl;name=pyasn1;unpack=0 \
    https://files.pythonhosted.org/packages/47/8d/d529b5d697919ba8c11ad626e835d4039be708a35b0d22de83a269a6682c/pyasn1_modules-0.4.2-py3-none-any.whl;name=pyasn1-modules;unpack=0 \
    https://files.pythonhosted.org/packages/8a/8c/824a686c4ba815ddb0722f9e66272088bccd4e1ae1d2f7015375e4a4fc7f/pydantic-2.14.4-py3-none-any.whl;name=pydantic;unpack=0 \
    https://files.pythonhosted.org/packages/5d/55/02aacb1a5294a227e44dfba6ae921d1ffe3fd296fad6caceef3ec685d10f/pydantic_core-2.50.5-cp312-cp312-manylinux2014_aarch64.manylinux_2_17_aarch64.whl;name=pydantic-core;unpack=0 \
    https://files.pythonhosted.org/packages/46/4f/bc2ac8e6c624bade0e76dd1ad1a9af9926f212b556468f4345db94acc375/scikit_learn-1.10.0-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl;name=scikit-learn;unpack=0 \
    https://files.pythonhosted.org/packages/75/9a/2e71719f31eaefe0e3a1706c4a1ded94e664bfd95ffca2b219a671faee01/scipy-1.18.1-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl;name=scipy;unpack=0 \
    https://files.pythonhosted.org/packages/e9/44/75a9c9421471a6c4805dbf2356f7c181a29c1879239abab1ea2cc8f38b40/sniffio-1.3.1-py3-none-any.whl;name=sniffio;unpack=0 \
    https://files.pythonhosted.org/packages/06/d1/464b5fca3decdd0cfec8c47f7b4161a0b12972453201c1bf03811f367c5e/sounddevice-0.5.1-py3-none-any.whl;name=sounddevice;unpack=0 \
    https://files.pythonhosted.org/packages/d7/c1/eb8f9debc45d3b7918a32ab756658a0904732f75e555402972246b0b8e71/tenacity-9.1.4-py3-none-any.whl;name=tenacity;unpack=0 \
    https://files.pythonhosted.org/packages/54/1b/831f2de4840a25db1dd7b1afea433ccafe6bb10aca07e13264f2079462d0/threadpoolctl-3.8.0-py3-none-any.whl;name=threadpoolctl;unpack=0 \
    https://files.pythonhosted.org/packages/51/e9/3a7820be2bb0fe53b6bc9c3be26d3d1158004e4c3ab953aa6840b955b1e9/truststore-0.10.5-py3-none-any.whl;name=truststore;unpack=0 \
    https://files.pythonhosted.org/packages/49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80/typing_extensions-4.16.0-py3-none-any.whl;name=typing-extensions;unpack=0 \
    https://files.pythonhosted.org/packages/de/0c/ea2544850a7c135e15033a5c7a8e7211136184b7ae63e2239d557c2b3019/typing_inspection-0.4.5-py3-none-any.whl;name=typing-inspection;unpack=0 \
"

SRC_URI[annotated-types.sha256sum] = "f072f4d804ea359e4eaf198b1af7a8b0943881a87f31bb764f8bf219bb9419e0"
SRC_URI[anyio.sha256sum] = "c66ae634e0b8228396b801741beb3294326d4b6102f7bba4041c0dfb58c29026"
SRC_URI[cloudpickle.sha256sum] = "1654f4f18e416447210a63c5c25a135d65a292156aa5fa519dfa4baf7726dddb"
SRC_URI[distro.sha256sum] = "7bffd925d65168f85027d8da9af6bddab658135b840670a223589bc0c8ef02b2"
SRC_URI[flatbuffers.sha256sum] = "7634f50c427838bb021c2d66a3d1168e9d199b0607e6329399f04846d42e20b4"
SRC_URI[google-auth.sha256sum] = "9d8b9b1601b836645c6a98d64a04bfff435025753574f83d4bce9f228a8c0a62"
SRC_URI[google-genai.sha256sum] = "64ec53a556dfb0640c426385a69dfbe9d4b2a23910e1e93a4c98eac57959de46"
SRC_URI[h11.sha256sum] = "63cf8bbe7522de3bf65932fda1d9c2772064ffb3dae62d55932da54b31cb6c86"
SRC_URI[httpcore2.sha256sum] = "7efa2a2bb6ee1c499859276252e65083b7ac434f9781a96c9a6d7178b9eec252"
SRC_URI[httpx2.sha256sum] = "72412b3d2491b60287ed0d261b197e3b1b884212a2054925cc486a8f3d878372"
SRC_URI[joblib.sha256sum] = "3dbbf9f6e4b592a2357b854608e980fe6390d131d7a82f011a377ef2ebef7aba"
SRC_URI[narwhals.sha256sum] = "0c24d825592f8dee23e9fc869d7a129456481f6e7708def3091d04f68efafde6"
SRC_URI[numpy.sha256sum] = "a0750f2156d53446caca85663d0b65d67214e1664b9050454a731ea1418d176a"
SRC_URI[onnxruntime.sha256sum] = "e36c187006e7a7c8b8d6d57f1a209dd63f52430dca6c282b177718ad6b841054"
SRC_URI[openwakeword.sha256sum] = "6f423a4e3ae9dd0e3cd12b50ff8abf69679f687b4ab349d7c82c021c0e2abc9d"
SRC_URI[packaging.sha256sum] = "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2"
SRC_URI[protobuf.sha256sum] = "368db08a4a6eacc7e49aef867bda17fb7c41cf1e96acab55dd199647717a5a9c"
SRC_URI[pyasn1.sha256sum] = "4017b0fce125096b8573b39c989fdb1a4b19cf761e683398184550fea0e66587"
SRC_URI[pyasn1-modules.sha256sum] = "29253a9207ce32b64c3ac6600edc75368f98473906e8fd1043bd6b5b1de2c14a"
SRC_URI[pydantic.sha256sum] = "653a2ad9f6d8858529c77c72717d0ea991d6c6837fe683246b2f4b2bbfc3fadc"
SRC_URI[pydantic-core.sha256sum] = "07a62d44515d674d750cfd86b7ce1dd93111be870f378d7c27b37aeb78d0cb4a"
SRC_URI[scikit-learn.sha256sum] = "57d8a58fffd6ce1827f74911ad06d28173dcab479caec25037add6f6306764b3"
SRC_URI[scipy.sha256sum] = "3c085faa2cfa879c5141df483f836f4d691045a078224a670fa570fa01612d89"
SRC_URI[sniffio.sha256sum] = "2f6da418d1f1e0fddd844478f41680e794e6051915791a034ff65e5f100525a2"
SRC_URI[sounddevice.sha256sum] = "e2017f182888c3f3c280d9fbac92e5dbddac024a7e3442f6e6116bd79dab8a9c"
SRC_URI[tenacity.sha256sum] = "6095a360c919085f28c6527de529e76a06ad89b23659fa881ae0649b867a9d55"
SRC_URI[threadpoolctl.sha256sum] = "f1b49c82704d50f13ffae019c727b0fa4f6791a58f48f06a09c45face1be66da"
SRC_URI[truststore.sha256sum] = "9aaaedaefaf06d8b206278cf8b5012bc897f485a874503501e12d776df78951c"
SRC_URI[typing-extensions.sha256sum] = "481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8"
SRC_URI[typing-inspection.sha256sum] = "bc210535442b39e1bf2805e0c7a17dfd6a4ace760c84c7f7d16245d23a6b1c39"
