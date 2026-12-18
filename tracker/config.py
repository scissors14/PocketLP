"""Configuration for the Uniswap Position & Yield Tracking Agent.

All addresses verified live on-chain 2026-12-06 (see build notes).
"""
from pathlib import Path

# ---------------------------------------------------------------- user config
import os
WALLET = os.environ.get("PLP_WALLET", "0x" + "0" * 40)  # set PLP_WALLET to the wallet you want to track
ACTIVE_CHAINS = ['ethereum', 'optimism', 'bnb', 'gnosis', 'unichain', 'polygon', 'monad', 'sonic', 'xlayer', 'lens', 'boba', 'filecoin', 'zksync', 'worldchain', 'hyperevm', 'moonbeam', 'sei', 'soneium', 'tempo', 'megaeth', 'robinhood', 'mantle', 'arc', 'base', 'arbitrum', 'celo', 'avalanche', 'ink', 'linea', 'elysium', 'taiko', 'scroll', 'zora']

HOME = Path.home()
CACHE_FILE = HOME / "uniswap_positions_cache.json"
LEDGER_FILE = HOME / "uniswap_yield_ledger.csv"
REPORT_FILE = HOME / "uniswap_latest_report.md"

IL_ALERT_THRESHOLD_PCT = 5.0

# Manual baseline per position key "<chain>:<v3|v4>:<tokenId>".
# Fields: usd (initial deposit), token0 / token1 (initial coin amounts),
#         date (YYYY-MM-DD), claimed_fees_usd (fees claimed before tracking).
# If absent, the first recorded snapshot becomes the baseline.
INITIAL_DEPOSITS_OVERRIDE = {
    # "ethereum:v3:12345": {"usd": 5000, "token0": 1.2, "token1": 2500,
    #                       "date": "2026-11-15", "claimed_fees_usd": 0},
}

# ------------------------------------------------------------- RPC endpoints
RPCS = {
    'ethereum': ['https://cloudflare-eth.com', 'https://ethereum-rpc.publicnode.com', 'https://mainnet.gateway.tenderly.co'],
    'optimism': ['https://mainnet.optimism.io', 'https://optimism-rpc.publicnode.com', 'https://optimism.gateway.tenderly.co'],
    'bnb': ['https://1rpc.io/bnb', 'https://bsc-dataseed1.bnbchain.org', 'https://bsc-dataseed2.bnbchain.org'],
    'gnosis': ['https://gnosis.drpc.org', 'https://rpc.gnosischain.com', 'https://rpc.gnosis.gateway.fm'],
    'unichain': ['https://unichain.drpc.org', 'https://mainnet.unichain.org', 'https://unichain-rpc.publicnode.com'],
    'polygon': ['https://polygon.drpc.org', 'https://rpc-mainnet.matic.quiknode.pro', 'https://polygon-bor-rpc.publicnode.com'],
    'monad': ['https://rpc1.monad.xyz', 'https://rpc.monad.xyz'],
    'sonic': ['https://rpc.soniclabs.com', 'https://sonic-rpc.publicnode.com', 'https://sonic.drpc.org'],
    'xlayer': ['https://rpc.xlayer.tech', 'https://xlayerrpc.okx.com', 'https://api.blockvectra.com/v1/xlayer_mainnet/public'],
    'lens': ['https://rpc.lens.xyz'],
    'boba': ['https://mainnet.boba.network', 'https://boba-ethereum.gateway.tenderly.co', 'https://gateway.tenderly.co/public/boba-ethereum'],
    'filecoin': ['https://api.node.glif.io/', 'https://rpc.ankr.com/filecoin', 'https://filfox.info/rpc/v1'],
    'zksync': ['https://mainnet.era.zksync.io', 'https://zksync.drpc.org'],
    'worldchain': ['https://worldchain-mainnet.g.alchemy.com/public', 'https://480.rpc.thirdweb.com'],
    'hyperevm': ['https://rpc.hyperliquid.xyz/evm'],
    'moonbeam': ['https://rpc.api.moonbeam.network', 'https://moonbeam.api.onfinality.io/public'],
    'sei': ['https://sei.drpc.org', 'https://evm-rpc.sei-apis.com'],
    'soneium': ['https://rpc.soneium.org'],
    'tempo': ['https://rpc.mainnet.tempo.xyz'],
    'megaeth': ['https://mainnet.megaeth.com/rpc'],
    'robinhood': ['https://rpc.mainnet.chain.robinhood.com', 'https://robinhood-rpc.publicnode.com', 'https://robinhood.drpc.org'],
    'mantle': ['https://rpc.mantle.xyz', 'https://mantle-rpc.publicnode.com'],
    'arc': ['https://rpc.mainnet.arc.io', 'https://rpc.blockdaemon.mainnet.arc.io', 'https://rpc.drpc.mainnet.arc.io'],
    'base': ['https://mainnet.base.org/', 'https://base.gateway.tenderly.co', 'https://base-rpc.publicnode.com'],
    'arbitrum': ['https://arb1.arbitrum.io/rpc', 'https://arbitrum-one-rpc.publicnode.com', 'https://xrpc.cl/arbitrum'],
    'celo': ['https://celo.drpc.org', 'https://forno.celo.org'],
    'avalanche': ['https://api.avax.network/ext/bc/C/rpc', 'https://avalanche-c-chain-rpc.publicnode.com', 'https://avalanche-rpc.blockreq.com/v1/rpc/public'],
    'ink': ['https://rpc-gel.inkonchain.com', 'https://rpc-qnd.inkonchain.com'],
    'linea': ['https://linea.drpc.org', 'https://rpc.linea.build', 'https://linea-rpc.publicnode.com'],
    'elysium': ['https://rpc.elysium.kinetiq.xyz'],
    'taiko': ['https://rpc.mainnet.taiko.xyz', 'https://taiko-rpc.publicnode.com'],
    'scroll': ['https://scroll.drpc.org', 'https://rpc.scroll.io', 'https://scroll-rpc.publicnode.com'],
    'zora': ['https://rpc.zora.energy', 'https://rpc.zora.energy/'],
}

# ------------------------------------------------- Uniswap v3 per-chain (PM + factory)
# NOTE: Base uses DIFFERENT v3 periphery addresses than every other chain
# (0xC3644... is an uninitialized stub on Base).
V3 = {
    'ethereum': {'pm': '0xC36442b4a4522E871399CD717aBDD847Ab11FE88', 'factory': '0x1F98431c8aD98523631AE4a59f267346ea31F984'},
    'optimism': {'pm': '0xC36442b4a4522E871399CD717aBDD847Ab11FE88', 'factory': '0x1F98431c8aD98523631AE4a59f267346ea31F984'},
    'bnb': {'pm': '0x7b8A01B39D58278b5DE7e48c8449c9f4F5170613', 'factory': '0xdB1d10011AD0Ff90774D0C6Bb92e5C5c8b4461F7'},
    'gnosis': {'pm': '0xAE8fbE656a77519a7490054274910129c9244FA3', 'factory': '0xe32F7dD7e3f098D518ff19A22d5f028e076489B1'},
    'unichain': {'pm': '0x943e6e07a7E8E791dAFC44083e54041D743C46E9', 'factory': '0x1F98400000000000000000000000000000000003'},
    'polygon': {'pm': '0xC36442b4a4522E871399CD717aBDD847Ab11FE88', 'factory': '0x1F98431c8aD98523631AE4a59f267346ea31F984'},
    'monad': {'pm': '0x7197E214c0b767cFB76Fb734ab638E2c192F4E53', 'factory': '0x204FAca1764B154221e35c0d20aBb3c525710498'},
    'sonic': {'pm': '0x743E03cceB4af2efA3CC76838f6E8B50B63F184c', 'factory': '0xcb2436774C3e191c85056d248EF4260ce5f27A9D'},
    'xlayer': {'pm': '0x315e413A11AB0df498eF83873012430ca36638Ae', 'factory': '0x4B2ab38DBF28D31D467aA8993f6c2585981D6804'},
    'lens': {'pm': '0xC5d0CAaE8aa00032F6DA993A69Ffa6ff80b5F031', 'factory': '0xe0704DB90bcAA1eAFc00E958FF815Ab7aa11Ef47'},
    'boba': {'pm': '0x0bfc9aC7E52f38EAA6dC8d10942478f695C6Cf71', 'factory': '0xFFCd7Aed9C627E82A765c3247d562239507f6f1B'},
    'filecoin': {'pm': '0x4cd986dD509fbB6A695aE971d5C56c8795f640ee', 'factory': '0xB4C47eD546Fc31E26470a186eC2C5F19eF09BA41'},
    'zksync': {'pm': '0x0616e5762c1E7Dc3723c50663dF10a162D690a86', 'factory': '0x8FdA5a7a8dCA67BBcDd10F02Fa0649A937215422'},
    'worldchain': {'pm': '0xec12a9F9a09f50550686363766Cc153D03c27b5e', 'factory': '0x7a5028BDa40e7B173C278C5342087826455ea25a'},
    'hyperevm': {'pm': '0x39654A85A4C05127f5Fd6ED22CAeC077A0fB1377', 'factory': '0xf0db7b58379503491d857dB50AC9ece64c653918'},
    'moonbeam': {'pm': '0x9036D0DcB5a059C9371B05D508f0072Df773854e', 'factory': '0x28f1158795A3585CaAA3cD6469CD65382b89BB70'},
    'sei': {'pm': '0x8B3c541c30f9b29560f56B9E44b59718916B69EF', 'factory': '0x75FC67473A91335B5b8F8821277262a13B38c9b3'},
    'soneium': {'pm': '0x56C1205B0244332011C1E866F4eA5384EB6Bfa2c', 'factory': '0x42aE7Ec7ff020412639d443E245D936429Fbe717'},
    'tempo': {'pm': '0xb71C33f096CEabDC0229110e0d76a6382d01C633', 'factory': '0x24a3d4757E330890A8b8978028c9e58E04611fd6'},
    'megaeth': {'pm': '0xCDc86e98184e96436F733a8Bf31BD4F0214E6D7d', 'factory': '0x3a5F0CD7d62452b7f899B2A5758BFa57be0dE478'},
    'robinhood': {'pm': '0x73991a25C818Bf1f1128dEAaB1492D45638DE0D3', 'factory': '0x1f7d7550B1b028f7571E69A784071F0205FD2EfA'},
    'mantle': {'pm': '0x5911cB3633e764939edc2d92b7e1ad375Bb57649', 'factory': '0x0d922Fb1Bc191F64970ac40376643808b4B74Df9'},
    'arc': {'pm': '0x39654A85A4C05127f5Fd6ED22CAeC077A0fB1377', 'factory': '0xf0db7b58379503491d857dB50AC9ece64c653918'},
    'base': {'pm': '0x03a520b32C04BF3bEEf7BEb72E919cf822Ed34f1', 'factory': '0x33128a8fC17869897dcE68Ed026d694621f6FDfD'},
    'arbitrum': {'pm': '0xC36442b4a4522E871399CD717aBDD847Ab11FE88', 'factory': '0x1F98431c8aD98523631AE4a59f267346ea31F984'},
    'celo': {'pm': '0x3d79EdAaBC0EaB6F08ED885C05Fc0B014290D95A', 'factory': '0xAfE208a311B21f13EF87E33A90049fC17A7acDEc'},
    'avalanche': {'pm': '0x655C406EBFa14EE2006250925e54ec43AD184f8B', 'factory': '0x740b1c1de25031C31FF4fC9A62f554A55cdC1baD'},
    'ink': {'pm': '0xC0836E5B058BBE22ae2266e1AC488A1A0fD8DCE8', 'factory': '0x640887A9ba3A9C53Ed27D0F7e8246A4F933f3424'},
    'linea': {'pm': '0x4615C383F85D0a2BbED973d83ccecf5CB7121463', 'factory': '0x31FAfd4889FA1269F7a13A66eE0fB458f27D72A9'},
    'elysium': {'pm': '0xF025e0Fe9E331A0eF05c2ad3C4E9C64b625cda6f', 'factory': '0x1707327F626496A7b5b3872e7E4d2879Df7d7a9f'},
    'taiko': {'pm': '0x8B3c541c30f9b29560f56B9E44b59718916B69EF', 'factory': '0x75FC67473A91335B5b8F8821277262a13B38c9b3'},
    'scroll': {'pm': '0xB39002E4033b162fAc607fc3471E205FA2aE5967', 'factory': '0x70C62C8b8e801124A4Aa81ce07b637A3e83cb919'},
    'zora': {'pm': '0xbC91e8DfA3fF18De43853372A3d7dfe585137D78', 'factory': '0x7145F8aeef1f6510E92164038E1B6F8cB2c42Cbb'},
}
TICKLENS = "0x16829e6C97e2B29cd47622A6079888D71871c101"  # v3-periphery TickLens, same address on all v3 chains

# ------------------------------------------------- Uniswap v4 per-chain (from developers.uniswap.org deployments feed)
V4 = {
    'ethereum': {'pm': '0xbD216513d74C8cf14cf4747E6AaA6420FF64ee9e', 'pool_manager': '0x000000000004444c5dc75cB358380D2e3dE08A90', 'state_view': '0x7fFE42C4a5DEeA5b0feC41C94C136Cf115597227'},
    'optimism': {'pm': '0x3C3Ea4B57a46241e54610e5f022E5c45859A1017', 'pool_manager': '0x9a13F98Cb987694C9F086b1F5eB990EeA8264Ec3', 'state_view': '0xc18a3169788F4F75A170290584ECA6395C75Ecdb'},
    'bnb': {'pm': '0x7A4a5c919aE2541AeD11041A1AEeE68f1287f95b', 'pool_manager': '0x28e2Ea090877bF75740558f6BFB36A5ffeE9e9dF', 'state_view': '0xd13Dd3D6E93f276FAfc9Db9E6BB47C1180aeE0c4'},
    'unichain': {'pm': '0x4529A01c7A0410167c5740C487A8DE60232617bf', 'pool_manager': '0x1F98400000000000000000000000000000000004', 'state_view': '0x86e8631A016F9068C3f085fAF484Ee3F5fDee8f2'},
    'polygon': {'pm': '0x1Ec2eBf4F37E7363FDfe3551602425af0B3ceef9', 'pool_manager': '0x67366782805870060151383F4BbFF9daB53e5cD6', 'state_view': '0x5eA1bD7974c8A611cBAB0bDCAFcB1D9CC9b3BA5a'},
    'monad': {'pm': '0x5b7eC4a94fF9beDb700fb82aB09d5846972F4016', 'pool_manager': '0x188d586Ddcf52439676Ca21A244753fA19F9Ea8e', 'state_view': '0x77395F3b2E73aE90843717371294fa97cC419D64'},
    'xlayer': {'pm': '0xcF1EAFC6928dC385A342E7C6491d371d2871458b', 'pool_manager': '0x360E68faCcca8cA495c1B759Fd9EEe466db9FB32', 'state_view': '0x76Fd297e2D437cd7f76d50F01AfE6160f86e9990'},
    'worldchain': {'pm': '0xC585E0f504613b5fBf874F21Af14c65260fB41fA', 'pool_manager': '0xb1860D529182ac3BC1F51Fa2ABd56662b7D13f33', 'state_view': '0x51D394718bc09297262e368c1A481217FdEB71eb'},
    'hyperevm': {'pm': '0x0d7Ab5B3db668128Aff6F70C4eBC71D7d4DA9bf9', 'pool_manager': '0x12D4Fd9C5DeDd00ab8a0bCe2CF0167bbf94b6B1F', 'state_view': '0x1656326235cb9E34Cb58CaDe53AE30789AB32A1A'},
    'soneium': {'pm': '0x1b35d13a2E2528f192637F14B05f0Dc0e7dEB566', 'pool_manager': '0x360E68faCcca8cA495c1B759Fd9EEe466db9FB32', 'state_view': '0x76Fd297e2D437cd7f76d50F01AfE6160f86e9990'},
    'tempo': {'pm': '0x3Fc79444F8EACc1894775493Ff3Fa41f1e35Ce11', 'pool_manager': '0x33620f62C5b9B2086dD6b62F4A297A9f30347029', 'state_view': '0x21B954fBa3F5ddEbe77Ef2D47A3100c066908B2A'},
    'megaeth': {'pm': '0x9AE0921E981AAa7308f176F8d4F9129b9247C89D', 'pool_manager': '0xaCB7e78fa05D562e0A5D3089ec896D57D057d38E', 'state_view': '0x726f84e1DFb8d375a365e0808282f40D52D3E4e8'},
    'robinhood': {'pm': '0x58daec3116aae6D93017bAAea7749052E8a04fA7', 'pool_manager': '0x8366a39CC670B4001A1121B8F6A443A643e40951', 'state_view': '0xF3334192D15450CdD385c8B70e03f9A6bD9E673b'},
    'arc': {'pm': '0x6049c9a0e26405C0985f9E3685C87d0aE917f82B', 'pool_manager': '0x8366a39CC670B4001A1121B8F6A443A643e40951', 'state_view': '0xF3334192D15450CdD385c8B70e03f9A6bD9E673b'},
    'base': {'pm': '0x7C5f5A4bBd8fD63184577525326123B519429bDc', 'pool_manager': '0x498581fF718922c3f8e6A244956aF099B2652b2b', 'state_view': '0xA3c0c9b65baD0b08107Aa264b0f3dB444b867A71'},
    'arbitrum': {'pm': '0xd88F38F930b7952f2DB2432Cb002E7abbF3dD869', 'pool_manager': '0x360E68faCcca8cA495c1B759Fd9EEe466db9FB32', 'state_view': '0x76Fd297e2D437cd7f76d50F01AfE6160f86e9990'},
    'celo': {'pm': '0xf7965f3981e4D5BC383BfBCb61501763e9068CA9', 'pool_manager': '0x288dc841A52FCA2707c6947B3A777c5E56cd87BC', 'state_view': '0xbc21f8720BABf4b20d195eE5C6e99c52b76F2bfb'},
    'avalanche': {'pm': '0xB74b1F14d2754AcfcbBe1a221023a5cf50Ab8ACD', 'pool_manager': '0x06380C0e0912312B5150364B9DC4542BA0DbBc85', 'state_view': '0xc3c9e198C735a4b97e3e683f391cCBDD60B69286'},
    'ink': {'pm': '0x1b35d13a2E2528f192637F14B05f0Dc0e7dEB566', 'pool_manager': '0x360E68faCcca8cA495c1B759Fd9EEe466db9FB32', 'state_view': '0x76Fd297e2D437cd7f76d50F01AfE6160f86e9990'},
    'linea': {'pm': '0xdDCAD5775B2816a87495f207731b3571D7EE3c76', 'pool_manager': '0x248083Fb965359d82b06C1F5322480Dcfc1AD857', 'state_view': '0xE861de206E460A8b936b05ad3816520B58ccDf9b'},
    'elysium': {'pm': '0x1d1C51b9d07fD27d36412A2b66CC23D19Eb3E518', 'pool_manager': '0xE2e105d3F7209A9DA11f83cCf3E7398a753823F1', 'state_view': '0x27eD73aE0652fdCf71d6793412A7525f32bE9dfE'},
    'zora': {'pm': '0xf66C7b99e2040f0D9b326B3b7c152E9663543D63', 'pool_manager': '0x0575338e4C17006aE181B47900A84404247CA30f', 'state_view': '0x385785Af07d63b50d0a0ea57C4FF89D06adf7328'},
}
NATIVE = "0x0000000000000000000000000000000000000000"
NATIVE_SYMBOL = {'ethereum': 'ETH', 'optimism': 'ETH', 'bnb': 'BNB', 'gnosis': 'XDAI', 'unichain': 'ETH', 'polygon': 'POL', 'monad': 'MON', 'sonic': 'S', 'xlayer': 'OKB', 'lens': 'GHO', 'boba': 'ETH', 'filecoin': 'FIL', 'zksync': 'ETH', 'worldchain': 'ETH', 'hyperevm': 'HYPE', 'moonbeam': 'GLMR', 'sei': 'SEI', 'soneium': 'ETH', 'tempo': 'USD', 'megaeth': 'ETH', 'robinhood': 'ETH', 'mantle': 'MNT', 'arc': 'USDC', 'base': 'ETH', 'arbitrum': 'ETH', 'celo': 'CELO', 'avalanche': 'AVAX', 'ink': 'ETH', 'linea': 'ETH', 'elysium': 'HYPE', 'taiko': 'ETH', 'scroll': 'ETH', 'zora': 'ETH'}
# Display names + EVM chain ids for every chain in the registry (source: developers.uniswap.org/deployments.json feed, 2026-12-16).
CHAIN_NAMES = {'ethereum': 'Ethereum', 'optimism': 'Optimism', 'bnb': 'BNB Chain', 'gnosis': 'Gnosis', 'unichain': 'Unichain', 'polygon': 'Polygon', 'monad': 'Monad', 'sonic': 'Sonic', 'xlayer': 'X Layer', 'lens': 'Lens', 'boba': 'Boba', 'filecoin': 'Filecoin', 'zksync': 'zkSync', 'worldchain': 'World Chain', 'hyperevm': 'HyperEVM', 'moonbeam': 'Moonbeam', 'sei': 'Sei', 'soneium': 'Soneium', 'tempo': 'Tempo', 'megaeth': 'MegaETH', 'robinhood': 'Robinhood Chain', 'mantle': 'Mantle', 'arc': 'Arc', 'base': 'Base', 'arbitrum': 'Arbitrum', 'celo': 'Celo', 'avalanche': 'Avalanche', 'ink': 'Ink', 'linea': 'Linea', 'elysium': 'Elysium', 'taiko': 'Taiko', 'scroll': 'Scroll', 'zora': 'Zora'}
CHAIN_IDS = {'ethereum': 1, 'optimism': 10, 'bnb': 56, 'gnosis': 100, 'unichain': 130, 'polygon': 137, 'monad': 143, 'sonic': 146, 'xlayer': 196, 'lens': 232, 'boba': 288, 'filecoin': 314, 'zksync': 324, 'worldchain': 480, 'hyperevm': 999, 'moonbeam': 1284, 'sei': 1329, 'soneium': 1868, 'tempo': 4217, 'megaeth': 4326, 'robinhood': 4663, 'mantle': 5000, 'arc': 5042, 'base': 8453, 'arbitrum': 42161, 'celo': 42220, 'avalanche': 43114, 'ink': 57073, 'linea': 59144, 'elysium': 99901, 'taiko': 167000, 'scroll': 534352, 'zora': 7777777}

# ------------------------------------- USD price sources (CoinGecko id by (chain, address))
COINGECKO_BY_ADDR = {
    ("ethereum", NATIVE): "ethereum",
    ("ethereum", "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"): "ethereum",      # WETH
    ("ethereum", "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"): "usd-coin",      # USDC
    ("ethereum", "0x2791bca1f2de466168c84990c87f8fcb22596c2b"): "usd-coin",      # USDC.e
    ("ethereum", "0xdac17f958d2ee523a2206206994597c13d831ec7"): "tether",        # USDT
    ("ethereum", "0x2260fac5e5542a773aa44fbcfedf7c193bc2c599"): "wrapped-bitcoin",
    ("ethereum", "0x6b175474e89094c44da98b954eedeac495271d0f"): "dai",
    ("ethereum", "0x7f39c581f595b53c5cb19bd0b3f8d6f831f60d05"): "wrapped-steth",
    ("ethereum", "0x1f9840a85d5af5bf1d1762f925bdaddc4201f984"): "uniswap",
    ("ethereum", "0x912ce59144191c1204e64559fe8253a0e49e6548"): "arbitrum",
    ("ethereum", "0x4200000000000000000000000000000000000042"): "optimism",
    ("ethereum", "0x0d500b1d8e8ef31e21c99d1db9a64e436b2e4564"): "polygon-ecosystem-token",
    ("arbitrum", NATIVE): "ethereum",
    ("arbitrum", "0x82af49447d8a07e3bd95bd0d56f35e4193952390"): "ethereum",      # WETH
    ("arbitrum", "0xaf88d065e77c8cc2239327c5edb3a432268e5831"): "usd-coin",
    ("arbitrum", "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9"): "tether",
    ("arbitrum", "0x2f2a2543b76a4166549f7aab2e75bef0aefc5b0f"): "wrapped-bitcoin",
    ("arbitrum", "0x912ce59144191c1204e64559fe8253a0e49e6548"): "arbitrum",
    ("arbitrum", "0x0000000000000000000000000000000000000420"): "arbitrum",      # ARB
    ("base", NATIVE): "ethereum",
    ("base", "0x4200000000000000000000000000000000000006"): "ethereum",          # WETH
    ("base", "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"): "usd-coin",          # USDC
    ("base", "0x50c5725949a6f0c72e6c4a6c13df0276f2d1c844"): "usd-coin",          # USDC.e
    ("base", "0xdac17f958d2ee523a2206206994597c13d831ec7"): "tether",
    ("optimism", NATIVE): "ethereum",
    ("optimism", "0x4200000000000000000000000000000000000006"): "ethereum",      # WETH
    ("optimism", "0x0b2c639c533813f4aa9d7837caf62653d095ffc8"): "usd-coin",
    ("optimism", "0x68f180fcce6836688e9084f035309e29b004404c"): "tether",
    ("optimism", "0x4200000000000000000000000000000000000042"): "optimism",      # OP
    ("polygon", NATIVE): "polygon-ecosystem-token",
    ("polygon", "0x0d500b1d8e8ef31e21c99d1db9a64e436b2e4564"): "polygon-ecosystem-token",  # WMATIC/POL
    ("polygon", "0x3c499c542cef5e3811e1192ce70d8cc03d5c3359"): "usd-coin",
    ("polygon", "0xc2132d05d31c914a87c6611c10748aeb04b58e8f"): "tether",
    ("polygon", "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"): "ethereum",       # WETH
    ("robinhood", NATIVE): "ethereum",
    ("robinhood", "0x0bd7d308f8e1639fab988df18a8011f41ead73"): "ethereum",        # WETH (Robinhood Chain)
}
# Symbol fallback (bridged/unknown addresses) -> canonical CoinGecko id
COINGECKO_BY_SYMBOL = {
    "WETH": "ethereum", "ETH": "ethereum", "USDC": "usd-coin", "USDT": "tether",
    "WBTC": "wrapped-bitcoin", "DAI": "dai", "ARB": "arbitrum", "OP": "optimism",
    "POL": "polygon-ecosystem-token", "MATIC": "polygon-ecosystem-token",
    "UNI": "uniswap", "WSTETH": "wrapped-steth", "cbBTC": "coinbase-wrapped-btc",
    "USDP": "usd-coin",
    # wrapped/native tokens of the other Uniswap chains
    "WBNB": "binancecoin", "BNB": "binancecoin", "WAVAX": "avalanche-2", "AVAX": "avalanche-2",
    "CELO": "celo", "WCELO": "celo", "WS": "sonic-3", "S": "sonic-3",
    "WOKB": "okb", "OKB": "okb", "WHYPE": "hyperliquid", "HYPE": "hyperliquid",
    "WMNT": "mantle", "MNT": "mantle", "WSEI": "sei-network", "SEI": "sei-network",
    "WFIL": "filecoin", "FIL": "filecoin", "WGLMR": "moonbeam", "GLMR": "moonbeam",
    "WXDAI": "xdai", "XDAI": "xdai", "MON": "monad", "WLD": "worldcoin-wld",
    "USDC.E": "usd-coin", "USDBC": "usd-coin", "USDT0": "tether",
}

# ------------------------- v4 position discovery (non-Ethereum) ----------------
# Some chains expose no ERC-721 enumeration and full-range log scans are
# infeasible, so tokenIds can be seeded here (manual) and/or discovered
# incrementally from a persisted cursor (see v4._incremental_ids).
V4_TOKEN_IDS = {}

# Persisted scan cursor + discovered ids for incremental v4 tokenId discovery.
V4_SCAN_STATE = HOME / "uniswap_v4_scan.json"
# Max 500-block log chunks scanned per cron tick per chain (keeps RPC load sane).
V4_SCAN_MAX_CHUNKS = 400
