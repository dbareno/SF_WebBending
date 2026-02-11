import { type ClassValue, clsx } from 'clsx'

export function cn(...inputs: ClassValue[]) {
    return clsx(inputs)
}

export function formatNumber(num: number, decimals: number = 2): string {
    return new Intl.NumberFormat('es-CO', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
    }).format(num)
}

export function formatPercentage(value: number, decimals: number = 1): string {
    return `${formatNumber(value, decimals)}%`
}

export function formatTemperature(temp: number): string {
    return `${formatNumber(temp, 1)}°C`
}
