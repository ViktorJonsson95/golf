import React from 'react'
import PlayerCard from '@/components/PlayerCard'

const PLAYERS = ["Mackan", "ulrika", "Shaggy", "Toni", "Simon", "voldemo", "Bingel", "hola", "ant", "aloha"];

const Page = () => {
    return (
        <main className="flex min-h-0 flex-1 justify-center overflow-y-auto [--panel-padding:1rem] lg:items-center lg:overflow-hidden lg:[--panel-padding:2rem]">
            <div className="wii-panel grid h-fit w-full grid-cols-2 gap-x-4 gap-y-8 p-4 sm:grid-cols-3 md:grid-cols-4 lg:w-auto lg:grid-cols-5 lg:grid-rows-2 lg:gap-x-6 lg:gap-y-16 lg:p-8">
                {PLAYERS.map((name) => <PlayerCard key={name} name={name} />)}
            </div>
        </main>
    )
}

export default Page
