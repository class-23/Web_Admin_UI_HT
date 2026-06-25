/**
 * 宸ュ叿鍑芥暟妯″潡
 * 鎻愪緵閫氱敤宸ュ叿鍑芥暟
 */
window.Utils = (function () {
    'use strict';

    /**
     * 璇诲彇 Cookie 鍊?     * @param {string} name - Cookie 鍚嶇О
     * @returns {string|null}
     */
    function getCookie(name) {
        if (!document.cookie || document.cookie.length === 0) {
            return null;
        }
        var cookies = document.cookie.split(';');
        for (var i = 0; i < cookies.length; i++) {
            var cookie = cookies[i].trim();
            if (cookie.indexOf(name + '=') === 0) {
                return decodeURIComponent(cookie.substring(name.length + 1));
            }
        }
        return null;
    }

    /**
     * 鎵嬫満鍙疯劚鏁忥紝涓棿4浣嶆浛鎹负 ****
     * @param {string} phone - 瀹屾暣鎵嬫満鍙?     * @returns {string}
     */
    function maskPhone(phone) {
        if (!phone || phone.length !== 11) {
            return phone || '';
        }
        return phone.substring(0, 3) + '****' + phone.substring(7);
    }

    /**
     * 闃叉姈鍑芥暟
     * @param {Function} fn - 闇€瑕侀槻鎶栫殑鍑芥暟
     * @param {number} delay - 寤惰繜鏃堕棿锛堟绉掞級
     * @returns {Function}
     */
    function debounce(fn, delay) {
        var timer = null;
        return function () {
            var context = this;
            var args = arguments;
            if (timer) {
                clearTimeout(timer);
            }
            timer = setTimeout(function () {
                fn.apply(context, args);
                timer = null;
            }, delay || 300);
        };
    }

    /**
     * 鏃ユ湡鏍煎紡鍖?YYYY-MM-DD[ HH:MM:SS]
     * @param {string|Date} dateStr - 鏃ユ湡瀛楃涓叉垨 Date 瀵硅薄
     * @param {boolean} [withTime=false] - true 鏃惰緭鍑?YYYY-MM-DD HH:MM:SS
     * @returns {string}
     */
    function formatDate(dateStr, withTime) {
        if (!dateStr) return '';
        var date = new Date(dateStr);
        if (isNaN(date.getTime())) return dateStr;
        var year = date.getFullYear();
        var month = String(date.getMonth() + 1).padStart(2, '0');
        var day = String(date.getDate()).padStart(2, '0');
        var result = year + '-' + month + '-' + day;
        if (withTime) {
            var hours = String(date.getHours()).padStart(2, '0');
            var minutes = String(date.getMinutes()).padStart(2, '0');
            var seconds = String(date.getSeconds()).padStart(2, '0');
            result += ' ' + hours + ':' + minutes + ':' + seconds;
        }
        return result;
    }

    /**
     * 鑾峰彇棣栧瓧姣嶏紙鐢ㄤ簬澶村儚锛?     * @param {string} name - 鐢ㄦ埛鍚?     * @returns {string}
     */
    function getInitials(name) {
        if (!name) return '?';
        return name.charAt(0).toUpperCase();
    }

    /**
     * 鏍规嵁鐢ㄦ埛鍚?hash 鐢熸垚澶村儚鑳屾櫙鑹?     * @param {string} name - 鐢ㄦ埛鍚?     * @returns {string}
     */
    function generateAvatarColor(name) {
        if (!name) return '#CBD5E1';
        var colors = [
            '#0891B2', '#0E7490', '#155E75',
            '#16A34A', '#15803D',
            '#2563EB', '#1D4ED8',
            '#7C3AED', '#6D28D9',
            '#DC2626', '#B91C1C',
            '#EA580C', '#C2410C',
            '#D97706', '#B45309'
        ];
        var hash = 0;
        for (var i = 0; i < name.length; i++) {
            hash = name.charCodeAt(i) + ((hash << 5) - hash);
        }
        var index = Math.abs(hash) % colors.length;
        return colors[index];
    }

    return {
        getCookie: getCookie,
        maskPhone: maskPhone,
        debounce: debounce,
        formatDate: formatDate,
        getInitials: getInitials,
        generateAvatarColor: generateAvatarColor
    };
})();
