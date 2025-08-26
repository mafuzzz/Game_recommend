import "./index.scss";
import React,{ useState, useEffect, useRef } from "react";
import Header from "../../component/Header";
import GameFilter from "../../component/GameFilter";
import GameCard from "../../component/GameCard";



const analogGameData=[
    {
        "game_id": 1,
            "game_name": "Red Dead Redemption 2",
            "game_platform": "PlayStation",
            "game_rating": 9.7,
            "game_cover": "https://img3.doubanio.com/lpic/s29756927.jpg",
            "developer": "Rockstar",
            "game_description": "这是一款非常经典的动作冒险游戏",
            "tags": [
                "射击",
                "冒险",
                "动作"
            ]
    }
]

function Home() {

    const [selectedCategory, setSelectedCategory] = useState("全部");
    const [gameData,setGameData] = useState([]);
    const [isLoading, setIsLoading] = useState(true);
    const pageSize=50;
    const [hasMore, setHasMore] = useState(true);
    const [searchQuery, setSearchQuery] = useState("");
    const [currentPage, setCurrentPage] = useState(1);
    const loader = useRef(null); // 用于懒加载的观察器
    const [displayedData, setDisplayedData] = useState([]); // 当前展示的数据


    const fetchGameData = async (page = 1, category = "全部") =>{
        try{
            const token = localStorage.getItem('token');
            const params = new URLSearchParams();
            if (category && category !== "全部") params.append('tag', category);
            if (searchQuery && searchQuery.trim()) params.append('q', searchQuery.trim());
            const qs = params.toString();
            const response = await fetch(`http://127.0.0.1:8000/home/${page}/${qs ? `?${qs}` : ''}`, {
                headers: {
                    Authorization: `Token ${token}`
                }
            });//后端API
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data =await response.json();
            if (data.status === 200) {
                const games = data.data || [];
                if (page === 1) {
                  setGameData(games);
                  setDisplayedData(games);
                } else {
                  setDisplayedData((prev) => [...prev, ...games]);
                }
                const hasMoreFlag = data.pagination ? data.pagination.has_more : games.length === pageSize;
                setHasMore(hasMoreFlag);
              } else {
                console.error("Error in fetching data:", data.message);
              }
            
        }catch(error){
            console.error('Failed to fetch data:',error);
            
        }finally{
            setIsLoading(false);
        }
    };

    useEffect(() => {
        fetchGameData(currentPage, selectedCategory); // Initial data fetch
    }, [currentPage, selectedCategory]);

     // 创建 IntersectionObserver 实现懒加载
     useEffect(() => {
        const observer = new IntersectionObserver((entries) => {
            if (entries[0].isIntersecting && !isLoading && hasMore) {
                setCurrentPage((prev) => prev + 1); // 翻页
            }
        });

        if (loader.current) {
            observer.observe(loader.current);
        }

        return () => {
            if (loader.current) {
                observer.unobserve(loader.current);
            }
        };
    }, [isLoading, hasMore]);

    /*useEffect(() => {
        if(currentPage >1){
            loadMoreData();
        }
    },[currentPage]);*/

    const loadMoreData = () => {
        setCurrentPage((prev) => prev + 1); // 翻页
    };

    const getUniqueGames = (games) => {
        const gameIds = new Set();
        return games.filter((game) => {
            if (gameIds.has(game.game_id)) {
                return false;
            }
            gameIds.add(game.game_id);
            return true;
        });
    };

    const handleCategorySelect = (category) => {
        setSelectedCategory(category);
        setDisplayedData([]);
        setHasMore(true);
        setCurrentPage(1);
    };

    const handleSearch = (e) => {
        setSearchQuery(e.target.value);
    };

    const handleSearchKeyDown = (e) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            setDisplayedData([]);
            setHasMore(true);
            setCurrentPage(1);
            setIsLoading(true);
            fetchGameData(1, selectedCategory);
        }
    };

    /*const getGameDataByCategory = () => {
        if (selectedCategory === "全部") {
            
            return gameData;
        }
        return gameData.filter((game) => game.tags.includes(selectedCategory));
    };*/

    // 加载更多数据
    /*const loadMoreData = () => {
        const startIndex = currentPage * pageSize;
        const endIndex = startIndex + pageSize;
        const filteredData = selectedCategory === "全部"
            ? gameData
            : gameData.filter((game) => game.tags.includes(selectedCategory));

            if (startIndex >= filteredData.length) {
                setHasMore(false);
                return;
            }
            setDisplayedData((prev) => [
                ...prev,
                ...filteredData.slice(startIndex, endIndex),
            ]);
            setCurrentPage((prev) => prev + 1);
    };*/
    

    return (
        <div className="homePage">
            <Header />
            <div className="mainContentContainer">
            <div className="mainContent">
                <div className="mainContentLeft">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div className="gameListTitle">
                        游戏排行
                    </div>
                    <input
                        type="text"
                        placeholder="搜索游戏名..."
                        value={searchQuery}
                        onChange={handleSearch}
                        onKeyDown={handleSearchKeyDown}
                        style={{ padding: '8px 12px', borderRadius: '4px', border: '1px solid #ccc', width: '260px' }}
                    />
                    </div>
                    <hr />
                    <div className="gameList">
                    <GameFilter onCategorySelect={handleCategorySelect}
        selectedCategory={selectedCategory} />
        <hr />
                    <div className="gameListContent">
                    {isLoading ? (
                        <p>Loading...</p>
                        ) :  (
                        <>
                            <div className="gameListHeader"></div>
                            <ul>
                                        {getUniqueGames(displayedData).map((game) => (
                                            
                                            <GameCard 
                                            key={game.game_id}
                                            gameId={game.game_id} 
                                            gameName={game.game_name} 
                                            gameRating={game.game_rating}
                                            gamePlatform={game.game_platform} 
                                            gameCover={game.game_cover} 
                                            developer={game.developer} 
                                            tags={game.tags} />
                                        ))}
                                    </ul>
                                    <div
                                           
                                            style={{
                                                textAlign: "center",
                                                padding: "10px",
                                            }}
                                        >
                                            {hasMore ? (
                                                <button className="loadMore" onClick={loadMoreData} disabled={isLoading}>
                                                    {isLoading ? "加载中..." : "加载更多"}
                                                </button>
                                            ) : (
                                                <p>没有更多数据了</p>
                                            )}
                                        </div>
                        </>
                        
                        )}
                    </div>
                    </div>
                </div>
            </div>
        </div>
        </div>
    )
}

export default Home;