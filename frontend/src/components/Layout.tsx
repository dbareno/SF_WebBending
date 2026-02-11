import { Outlet } from 'react-router-dom'
import Sidebar from './Sidebar'
import Header from './Header'

export default function Layout() {
    return (
        <div
            className="flex h-screen overflow-hidden relative"
            style={{
                backgroundImage: 'url(/imgs/backgroundPage.jpg)',
                backgroundSize: 'cover',
                backgroundPosition: 'center',
                backgroundRepeat: 'no-repeat',
                backgroundAttachment: 'fixed'
            }}
        >
            {/* Overlay for better readability */}
            <div className="absolute inset-0 bg-white/80 backdrop-blur-sm"></div>

            {/* Content */}
            <div className="relative z-10 flex w-full">
                <Sidebar />

                <div className="flex-1 flex flex-col overflow-hidden">
                    <Header />

                    <main className="flex-1 overflow-y-auto scrollbar-thin p-6">
                        <div className="max-w-[1800px] mx-auto">
                            <Outlet />
                        </div>
                    </main>
                </div>
            </div>
        </div>
    )
}
